"""
Controlled Content Promotion Dry-Run & Disposable Promotion Engine (ED-CONTENT-02).

Read-only against target databases during dry-run. Requires explicit human
scientific approval, rights clearance, publication_eligible=True, active
Std 11-12 canonical topic mapping, and non-duplicate identity before promotion.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List


@dataclass
class PromotionDryRunReport:
    target_db: str
    total_candidates: int
    eligible_count: int
    rejected_count: int
    eligible_ids: List[str] = field(default_factory=list)
    rejections: List[Dict[str, Any]] = field(default_factory=list)
    rollback_requirement: str = "Single SQLite transaction; automatic ROLLBACK on any constraint or validation failure."


def dry_run_promote_assessments(
    candidates: List[Dict[str, Any]],
    target_db_path: Path,
) -> PromotionDryRunReport:
    con = sqlite3.connect(f"file:{target_db_path}?mode=ro", uri=True)
    active_topics = {
        r[0]: r[1]
        for r in con.execute(
            """
            SELECT t.id, st.grade_number
            FROM topics t
            JOIN chapters c ON t.chapter_id = c.id
            JOIN subjects s ON c.subject_id = s.id
            JOIN standards st ON s.standard_id = st.id
            WHERE t.is_active = 1
            """
        ).fetchall()
    }
    existing_ids = {r[0] for r in con.execute("SELECT id FROM mcq_questions").fetchall()}
    con.close()

    eligible_ids: List[str] = []
    rejections: List[Dict[str, Any]] = []
    seen_batch_ids = set()

    for c in candidates:
        cid = c.get("candidate_id", "")
        tid = c.get("topic_id", "")
        grade = c.get("grade")
        reasons: List[str] = []

        if grade not in (11, 12):
            reasons.append(f"RETIRED_OR_INVALID_GRADE: {grade}")
        if tid not in active_topics:
            reasons.append(f"MISSING_OR_INACTIVE_CANONICAL_TOPIC: {tid}")
        elif active_topics[tid] != grade:
            reasons.append(f"GRADE_MISMATCH_FOR_TOPIC: candidate={grade}, topic={active_topics[tid]}")
        if c.get("automated_validation_state") != "AUTOMATED_VALIDATION_PASSED":
            reasons.append(f"AUTOMATED_VALIDATION_NOT_PASSED: {c.get('automated_validation_state')}")
        if c.get("human_review_state") != "SCIENTIFICALLY_APPROVED":
            reasons.append(f"MISSING_HUMAN_APPROVAL: {c.get('human_review_state')}")
        if c.get("rights_state") in ("FORBIDDEN", "RESTRICTED_INTERNAL_PROCESSING_ONLY", "ORIGINAL_AUTHORED_DRAFT", None):
            reasons.append(f"MISSING_OR_FORBIDDEN_RIGHTS: {c.get('rights_state')}")
        if not c.get("publication_eligible", False):
            reasons.append("PUBLICATION_ELIGIBLE_FALSE")
        if cid in existing_ids or cid in seen_batch_ids:
            reasons.append(f"DUPLICATE_CANDIDATE_ID: {cid}")

        seen_batch_ids.add(cid)
        if reasons:
            rejections.append({"candidate_id": cid, "topic_id": tid, "reasons": reasons})
        else:
            eligible_ids.append(cid)

    return PromotionDryRunReport(
        target_db=str(target_db_path),
        total_candidates=len(candidates),
        eligible_count=len(eligible_ids),
        rejected_count=len(rejections),
        eligible_ids=eligible_ids,
        rejections=rejections,
    )


def promote_eligible_to_disposable_db(
    candidates: List[Dict[str, Any]],
    disposable_db_path: Path,
    simulate_failure_after_first: bool = False,
) -> Dict[str, int]:
    """Promote only dry-run-eligible candidates inside an atomic transaction."""
    report = dry_run_promote_assessments(candidates, disposable_db_path)
    eligible_set = set(report.eligible_ids)
    to_insert = [c for c in candidates if c.get("candidate_id") in eligible_set]

    con = sqlite3.connect(str(disposable_db_path))
    inserted = 0
    try:
        con.execute("BEGIN")
        for idx, c in enumerate(to_insert):
            if simulate_failure_after_first and idx >= 1:
                raise RuntimeError("Simulated mid-transaction failure to verify rollback.")
            opts = c.get("options") or {}
            con.execute(
                """
                INSERT INTO mcq_questions (
                    id, topic_id, question_text, option_a, option_b, option_c, option_d,
                    correct_option, explanation, difficulty, status, language, formal_assessment_eligible,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'APPROVED', 'en', 0, datetime('now'), datetime('now'))
                """,
                (
                    c["candidate_id"],
                    c["topic_id"],
                    c["statement"],
                    opts.get("A", "N/A"),
                    opts.get("B", "N/A"),
                    opts.get("C", "N/A"),
                    opts.get("D", "N/A"),
                    c["correct_answer"],
                    c["explanation"],
                    c.get("difficulty_estimate", "MEDIUM"),
                ),
            )
            inserted += 1
        con.commit()
    except Exception:
        con.rollback()
        con.close()
        raise
    con.close()
    return {"inserted": inserted, "rejected": report.rejected_count}
