"""Regression tests for ED-CURRICULUM-01 semantic curriculum reconstruction & migration."""

from __future__ import annotations

import json
import shutil
import sqlite3
import uuid
from pathlib import Path

import pytest

from backend.app.domain.curriculum.curriculum_migration import (
    TopicMigrationProposal,
    apply_curriculum_migration_disposable,
    plan_curriculum_migration,
)
from backend.app.domain.prediction.adaptive_revision_engine import (
    AdaptiveRevisionDecisionEngine,
    LearnerTopicState,
    PredictionMode,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNTIME_DB = REPO_ROOT / "data" / "edunavika_runtime.db"
RECONSTRUCTED_DB = REPO_ROOT / "data" / "staging" / "ed_curriculum_01_reconstructed.db"
MANIFEST_JSON = REPO_ROOT / "data" / "staging" / "ed_curriculum_01_manifest.json"
CANDIDATES_JSON = REPO_ROOT / "data" / "staging" / "ed_content_02_candidates.json"


@pytest.mark.local_corpus
def test_reconstructed_db_integrity_and_uuid_preservation() -> None:
    assert RECONSTRUCTED_DB.exists(), "Reconstructed staging DB missing"
    assert MANIFEST_JSON.exists(), "Reconstructed manifest JSON missing"

    rt_conn = sqlite3.connect(f"file:{RUNTIME_DB.as_posix()}?mode=ro", uri=True)
    rc_conn = sqlite3.connect(f"file:{RECONSTRUCTED_DB.as_posix()}?mode=ro", uri=True)
    try:
        assert rc_conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert rc_conn.execute("PRAGMA foreign_key_check").fetchall() == []

        rt_ids = {r[0] for r in rt_conn.execute("SELECT id FROM topics").fetchall()}
        rc_ids = {r[0] for r in rc_conn.execute("SELECT id FROM topics").fetchall()}
        assert len(rt_ids) == 624
        assert rt_ids == rc_ids, "Canonical topic UUIDs were altered"

        retired = rc_conn.execute(
            """
            SELECT COUNT(*)
            FROM topics t
            JOIN chapters c ON t.chapter_id = c.id
            JOIN subjects s ON c.subject_id = s.id
            JOIN standards st ON s.standard_id = st.id
            WHERE st.name LIKE '%9%' OR st.name LIKE '%10%'
            """
        ).fetchone()[0]
        assert retired == 0
    finally:
        rt_conn.close()
        rc_conn.close()


@pytest.mark.local_corpus
def test_manifest_counts_and_candidate_alignment() -> None:
    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
    topics = manifest["reconstructed_topics"]
    assert len(topics) == 624

    status_counts: dict[str, int] = {}
    for t in topics:
        st = t["semantic_status"]
        status_counts[st] = status_counts.get(st, 0) + 1

    assert status_counts["SOURCE_SECTION_PROPOSED"] == 171
    assert status_counts["UNMAPPED_PLACEHOLDER_RETAINED"] == 442
    assert status_counts["EXISTING_MEANINGFUL_PRESERVED"] == 11

    if CANDIDATES_JSON.exists():
        cand = json.loads(CANDIDATES_JSON.read_text(encoding="utf-8"))
        rc_conn = sqlite3.connect(f"file:{RECONSTRUCTED_DB.as_posix()}?mode=ro", uri=True)
        try:
            rc_ids = {r[0] for r in rc_conn.execute("SELECT id FROM topics").fetchall()}
            for lc in cand.get("learning_contents", []):
                assert lc["topic_id"] in rc_ids
            for mcq in cand.get("mcq_questions", []):
                assert mcq["topic_id"] in rc_ids
        finally:
            rc_conn.close()


@pytest.mark.local_database
def test_plan_curriculum_migration_readonly_and_negative_guards(tmp_path: Path) -> None:
    disposable = tmp_path / "disposable_plan.db"
    shutil.copy2(RUNTIME_DB, disposable)

    conn = sqlite3.connect(str(disposable))
    try:
        row = conn.execute(
            "SELECT id, chapter_id, title FROM topics WHERE title LIKE '% - Topic %' LIMIT 1"
        ).fetchone()
        assert row is not None
        valid_tid, valid_cid, _ = row

        other_row = conn.execute(
            "SELECT id, title FROM topics WHERE chapter_id = ? AND id != ? LIMIT 1",
            (valid_cid, valid_tid),
        ).fetchone()
        assert other_row is not None
        _, sibling_title = other_row

        # Positive dry-run
        ok_plan = plan_curriculum_migration(
            [
                TopicMigrationProposal(
                    topic_id=valid_tid,
                    chapter_id=valid_cid,
                    new_title="1.1 Verified Semantic Topic",
                    new_description="Grounded section description",
                )
            ],
            disposable,
        )
        assert ok_plan["status"] == "READY"
        assert ok_plan["valid_count"] == 1

        # Negative: invalid UUID + duplicate title + missing topic
        bad_plan = plan_curriculum_migration(
            [
                TopicMigrationProposal("not-a-uuid", valid_cid, "Valid", "Desc"),
                TopicMigrationProposal(valid_tid, valid_cid, sibling_title, "Dup"),
                TopicMigrationProposal(str(uuid.uuid4()), valid_cid, "Missing", "Desc"),
            ],
            disposable,
        )
        assert bad_plan["status"] == "BLOCKED"
        assert bad_plan["rejected_count"] == 3
        all_reasons = [r for item in bad_plan["rejected_proposals"] for r in item["reasons"]]
        assert "INVALID_TOPIC_UUID" in all_reasons
        assert "DUPLICATE_TITLE_IN_CHAPTER" in all_reasons
        assert "TOPIC_NOT_FOUND" in all_reasons

        # Negative: learner history guard
        conn.execute(
            """
            INSERT INTO topic_performances (
                id, student_id, topic_id, total_attempts, correct_attempts, accuracy,
                practice_count, revision_count, average_response_time, hint_usage_count, mastery_state,
                created_at, updated_at
            ) VALUES (?, ?, ?, 5, 4, 0.8, 1, 0, 1200.0, 0, 'DEVELOPING', '2026-01-01', '2026-01-01')
            """,
            (str(uuid.uuid4()), str(uuid.uuid4()), valid_tid),
        )
        # Negative: retired grade 10 guard
        std10_id = str(uuid.uuid4())
        subj10_id = str(uuid.uuid4())
        chap10_id = str(uuid.uuid4())
        top10_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO standards (id, grade_number, name, is_active, created_at, updated_at) VALUES (?, 10, 'Standard 10', 1, '2026-01-01', '2026-01-01')",
            (std10_id,),
        )
        conn.execute(
            "INSERT INTO subjects (id, standard_id, name, code, is_active, created_at, updated_at) VALUES (?, ?, 'Science', 'SCI10', 1, '2026-01-01', '2026-01-01')",
            (subj10_id, std10_id),
        )
        conn.execute(
            "INSERT INTO chapters (id, subject_id, chapter_number, title, is_active, created_at, updated_at) VALUES (?, ?, 1, 'Retired Ch', 1, '2026-01-01', '2026-01-01')",
            (chap10_id, subj10_id),
        )
        conn.execute(
            "INSERT INTO topics (id, chapter_id, topic_order, title, is_active, created_at, updated_at) VALUES (?, ?, 1, 'Retired Ch - Topic 1', 1, '2026-01-01', '2026-01-01')",
            (top10_id, chap10_id),
        )
        conn.commit()
    finally:
        conn.close()

    guarded_plan = plan_curriculum_migration(
        [
            TopicMigrationProposal(valid_tid, valid_cid, "Rename With History", "Desc"),
            TopicMigrationProposal(top10_id, chap10_id, "Retired Rename", "Desc"),
        ],
        disposable,
    )
    assert guarded_plan["status"] == "BLOCKED"
    reasons_by_tid = {r["topic_id"]: r["reasons"] for r in guarded_plan["rejected_proposals"]}
    assert "LEARNER_HISTORY_EXISTS" in reasons_by_tid[valid_tid]
    assert "RETIRED_GRADE_10" in reasons_by_tid[top10_id]


@pytest.mark.local_database
def test_disposable_migration_rollback_idempotency_and_protected_guard(tmp_path: Path) -> None:
    with pytest.raises(PermissionError):
        apply_curriculum_migration_disposable([], RUNTIME_DB)

    disposable = tmp_path / "disposable_apply.db"
    shutil.copy2(RUNTIME_DB, disposable)

    conn = sqlite3.connect(str(disposable))
    try:
        rows = conn.execute(
            "SELECT id, chapter_id, title FROM topics WHERE title LIKE '% - Topic %' LIMIT 2"
        ).fetchall()
    finally:
        conn.close()
    assert len(rows) == 2

    proposals = [
        TopicMigrationProposal(rows[0][0], rows[0][1], "1.1 Semantic One", "Desc 1"),
        TopicMigrationProposal(rows[1][0], rows[1][1], "1.2 Semantic Two", "Desc 2"),
    ]

    # Simulated failure must roll back completely
    with pytest.raises(RuntimeError, match="Simulated mid-migration failure"):
        apply_curriculum_migration_disposable(
            proposals, disposable, simulate_failure_after_first=True
        )

    conn = sqlite3.connect(str(disposable))
    try:
        t0_title = conn.execute(
            "SELECT title FROM topics WHERE id = ?", (rows[0][0],)
        ).fetchone()[0]
        assert t0_title == rows[0][2], "Atomic rollback failed"
    finally:
        conn.close()

    # Clean apply
    res1 = apply_curriculum_migration_disposable(proposals, disposable)
    assert res1["status"] == "APPLIED"
    assert res1["applied_count"] == 2
    assert res1["skipped_idempotent_count"] == 0

    # Idempotent re-run
    res2 = apply_curriculum_migration_disposable(proposals, disposable)
    assert res2["status"] == "APPLIED"
    assert res2["applied_count"] == 0
    assert res2["skipped_idempotent_count"] == 2


@pytest.mark.local_corpus
def test_downstream_adaptive_engine_compatibility_with_reconstructed_topic() -> None:
    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
    proposed = next(
        t for t in manifest["reconstructed_topics"] if t["semantic_status"] == "SOURCE_SECTION_PROPOSED"
    )

    engine = AdaptiveRevisionDecisionEngine()
    state = LearnerTopicState(
        learner_ref="student_test_1",
        topic_id=proposed["topic_id"],
        topic_title=proposed["proposed_title"],
        completed_attempts=5,
        correct_attempts=4,
        incorrect_attempts=1,
    )
    decision = engine.evaluate_decision(state, mode=PredictionMode.HEURISTIC_ONLY)
    assert decision.topic_id == proposed["topic_id"]
    assert decision.topic_title == proposed["proposed_title"]
    assert decision.mode == PredictionMode.HEURISTIC_ONLY
