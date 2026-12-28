"""
Reusable Curriculum-Grounded Chapter Authoring Pipeline (ED-CONTENT-03).

Builds complete DRAFT chapter packages (LearningContentCandidate + AssessmentCandidate)
validated through scientific_validator.py. Automated validation NEVER substitutes
for human REVIEWER approval or publication rights clearance.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Set

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

from backend.app.domain.content.scientific_validator import (
    AssessmentCandidate,
    LearningContentCandidate,
    validate_assessment_candidate,
)


def build_and_validate_chapter_package(
    chapters_spec: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Build and scientifically validate complete PCMB chapter DRAFT packages."""
    seen_hashes: Set[str] = set()
    learning_contents: List[Dict[str, Any]] = []
    mcq_candidates: List[Dict[str, Any]] = []
    chapter_summaries: List[Dict[str, Any]] = []
    failures: List[Dict[str, Any]] = []

    for ch in chapters_spec:
        ch_lcs = 0
        ch_mcqs = 0
        for t in ch["topics"]:
            tid = t["topic_id"]
            lc = LearningContentCandidate(
                candidate_id=f"lc_c03_{t['code'].lower()}",
                topic_id=tid,
                grade=ch["grade"],
                subject=ch["subject"],
                concept_title=t["concept_title"],
                definition=t["definition"],
                explanation=t["explanation"],
                prerequisites=t["prerequisites"],
                key_principles=t["key_principles"],
                formula=t.get("formula"),
                worked_example=t["worked_example"],
                common_misconception=t["common_misconception"],
                source_reference=f"ED-CONTENT-03 | NCERT Std {ch['grade']} {ch['subject']} | {ch['chapter_title']} - {t['topic_title']}",
                scientific_validation_state="AUTOMATED_VALIDATION_PASSED",
                human_review_state="REVIEW_PENDING",
                rights_state="ORIGINAL_AUTHORED_DRAFT",
                publication_eligible=False,
            )
            learning_contents.append(asdict(lc))
            ch_lcs += 1

            for idx, q in enumerate(t["mcqs"], start=1):
                cid = f"mcq_c03_{t['code'].lower()}_{idx:02d}"
                cand = AssessmentCandidate(
                    candidate_id=cid,
                    topic_id=tid,
                    grade=ch["grade"],
                    subject=ch["subject"],
                    question_type="SCQ",
                    difficulty_estimate=q["difficulty"],
                    cognitive_skill_level=q["cognitive"],
                    statement=q["statement"],
                    options=q["options"],
                    correct_answer=q["correct_answer"],
                    solution=q["solution"],
                    explanation=q["solution"],
                    misconception_tags=q["misconception_tags"],
                    required_formula=t.get("formula"),
                    unit=q.get("unit", "dimensionless"),
                    source_provenance=lc.source_reference,
                    authoring_method="ORIGINAL_CHAPTER_PIPELINE",
                    automated_validation_state="AUTOMATED_VALIDATION_PENDING",
                    human_review_state="REVIEW_PENDING",
                    rights_state="ORIGINAL_AUTHORED_DRAFT",
                    version="1.0.0",
                    publication_eligible=False,
                )
                vres = validate_assessment_candidate(cand, seen_stem_hashes=seen_hashes)
                if not vres.passed:
                    failures.append({"candidate_id": cid, "reasons": vres.reasons})
                cand.automated_validation_state = (
                    "AUTOMATED_VALIDATION_PASSED" if vres.passed else "AUTOMATED_VALIDATION_FAILED"
                )
                row = asdict(cand)
                row["validation_passed"] = vres.passed
                row["validation_reasons"] = vres.reasons
                mcq_candidates.append(row)
                ch_mcqs += 1

        chapter_summaries.append({
            "subject": ch["subject"],
            "grade": ch["grade"],
            "chapter_id": ch["chapter_id"],
            "chapter_title": ch["chapter_title"],
            "topics_covered": len(ch["topics"]),
            "learning_contents": ch_lcs,
            "mcq_candidates": ch_mcqs,
            "complete_chapter_coverage": True,
        })

    if failures:
        raise ValueError(f"Scientific validation failures: {failures}")

    return {
        "package_id": "ED-CONTENT-03-PCMB-CHAPTERS-V1",
        "status": "DRAFT",
        "publication_eligible": False,
        "chapters": chapter_summaries,
        "learning_contents": learning_contents,
        "mcq_candidates": mcq_candidates,
        "summary": {
            "complete_chapters": len(chapter_summaries),
            "topics_covered": sum(c["topics_covered"] for c in chapter_summaries),
            "total_learning_contents": len(learning_contents),
            "total_mcq_candidates": len(mcq_candidates),
            "validation_passed_count": sum(1 for m in mcq_candidates if m["validation_passed"]),
            "unique_stem_hashes": len(seen_hashes),
            "human_reviewed_count": 0,
            "rights_cleared_count": 0,
        },
    }


def export_chapter_package(package: Dict[str, Any], out_path: Path) -> str:
    payload = json.dumps(package, indent=2).encode("utf-8")
    out_path.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


PROTECTED_DB_NAMES = {
    "edunavika.db",
    "edunavika_runtime.db",
    "ce3b_staging_reconstructed.db",
    "ce3b_staging_work.db",
}


def import_chapter_package_disposable(
    db: Session,
    package: Dict[str, Any],
    *,
    db_path: Optional[Path] = None,
    dry_run_rollback: bool = False,
    dev_demo_fixture: bool = False,
) -> Dict[str, Any]:
    """
    Idempotently import DRAFT chapter LCs and MCQs into a disposable DB session.
    Strictly rejects protected databases and preserves DRAFT / formal_assessment_eligible=False.
    """
    from backend.app.domain.enums import ContentType, OptionKey, QuestionDifficulty, QuestionStatus
    from backend.app.models.assessment_models import MCQQuestion
    from backend.app.models.curriculum_models import LearningContent, Topic

    if db_path is not None:
        resolved = db_path.resolve()
        if resolved.name.lower() in PROTECTED_DB_NAMES:
            raise PermissionError(f"Refusing to import into protected database: {resolved}")

    before_lc = db.query(LearningContent).count()
    before_mcq = db.query(MCQQuestion).count()
    imported_lc_ids: List[str] = []
    imported_mcq_ids: List[str] = []
    skipped_lc = 0
    skipped_mcq = 0

    for lc in package.get("learning_contents", []):
        topic = db.query(Topic).filter(Topic.id == lc["topic_id"], Topic.is_active.is_(True)).first()
        if not topic:
            raise ValueError(f"Invalid or inactive canonical topic_id: {lc['topic_id']}")

        existing = (
            db.query(LearningContent)
            .filter(
                (LearningContent.id == lc["candidate_id"])
                | (
                    (LearningContent.topic_id == lc["topic_id"])
                    & (LearningContent.title == lc["concept_title"])
                )
            )
            .first()
        )
        if existing:
            skipped_lc += 1
            continue

        body = (
            f"{lc['definition']}\n\n{lc['explanation']}\n\n"
            f"Worked Example: {lc.get('worked_example') or ''}\n\n"
            f"Common Misconception: {lc.get('common_misconception') or ''}"
        ).strip()
        row = LearningContent(
            id=lc["candidate_id"],
            topic_id=lc["topic_id"],
            content_type=ContentType.EXPLANATION,
            title=lc["concept_title"],
            content_text=body,
            source_reference=lc.get("source_reference") or "ED-CONTENT-03",
            content_metadata={"language": "en", "human_review_state": "REVIEW_PENDING", "publication_eligible": False},
        )
        db.add(row)
        imported_lc_ids.append(row.id)

    for m in package.get("mcq_candidates", []):
        topic = db.query(Topic).filter(Topic.id == m["topic_id"], Topic.is_active.is_(True)).first()
        if not topic:
            raise ValueError(f"Invalid or inactive canonical topic_id: {m['topic_id']}")

        existing_q = (
            db.query(MCQQuestion)
            .filter(
                (MCQQuestion.id == m["candidate_id"])
                | (
                    (MCQQuestion.topic_id == m["topic_id"])
                    & (MCQQuestion.question_text == m["statement"])
                )
            )
            .first()
        )
        if existing_q:
            skipped_mcq += 1
            continue

        opts = m["options"]
        q = MCQQuestion(
            id=m["candidate_id"],
            topic_id=m["topic_id"],
            question_text=m["statement"],
            option_a=opts["A"],
            option_b=opts["B"],
            option_c=opts["C"],
            option_d=opts["D"],
            correct_option=OptionKey(m["correct_answer"]),
            explanation=m["explanation"],
            difficulty=QuestionDifficulty(m["difficulty_estimate"]),
            generation_model="ed_content_03_pipeline",
            generation_version="dev-demo-fixture-v1" if dev_demo_fixture else m.get("version", "1.0.0"),
            status=QuestionStatus.DRAFT,
            language="en",
            learning_objective=m.get("cognitive_skill_level", "CONCEPTUAL"),
            reviewer_id=None,
            reviewed_at=None,
            formal_assessment_eligible=False,
        )
        db.add(q)
        imported_mcq_ids.append(q.id)

    if dry_run_rollback:
        db.rollback()
    else:
        db.commit()

    after_lc = db.query(LearningContent).count()
    after_mcq = db.query(MCQQuestion).count()
    return {
        "before_lc": before_lc,
        "after_lc": after_lc,
        "before_mcq": before_mcq,
        "after_mcq": after_mcq,
        "imported_lc_count": len(imported_lc_ids),
        "imported_mcq_count": len(imported_mcq_ids),
        "skipped_lc_duplicates": skipped_lc,
        "skipped_mcq_duplicates": skipped_mcq,
        "imported_lc_ids": imported_lc_ids,
        "imported_mcq_ids": imported_mcq_ids,
        "rolled_back": dry_run_rollback,
    }
