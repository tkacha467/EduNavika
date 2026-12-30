"""Regression tests for ED-CURRICULUM-02 authoritative curriculum completion & migration."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from backend.app.domain.curriculum.curriculum_migration import (
    TopicMigrationProposal,
    apply_curriculum_migration_disposable,
    assert_safe_disposable_target,
    create_disposable_copy,
    plan_curriculum_migration,
)
from backend.app.domain.prediction.adaptive_revision_engine import (
    AdaptiveRevisionDecisionEngine,
    LearnerTopicState,
    PredictionMode,
)
from scripts.generate_canonical_manifest import generate_source_driven_manifest

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNTIME_DB = REPO_ROOT / "data" / "edunavika_runtime.db"
PROPOSED_DB = REPO_ROOT / "data" / "staging" / "ed_curriculum_02_proposed.db"
REGISTRY_JSON = REPO_ROOT / "data" / "curriculum" / "source_section_registry_v2.json"
MANIFEST_V2_JSON = REPO_ROOT / "data" / "curriculum" / "canonical_curriculum_manifest_v2.json"
GENERATOR_OUT = REPO_ROOT / "data" / "manifests" / "canonical_curriculum_manifest_v2_proposed.json"
REL_JSON = REPO_ROOT / "data" / "curriculum" / "curriculum_knowledge_relationships_v2.json"


@pytest.mark.local_corpus
def test_source_section_registry_and_manifest_v2_completeness() -> None:
    assert REGISTRY_JSON.exists()
    assert MANIFEST_V2_JSON.exists()
    assert REL_JSON.exists()

    reg = json.loads(REGISTRY_JSON.read_text(encoding="utf-8"))
    assert reg["total_sections"] == 1749
    assert reg["top_level_sections"] == 1241
    assert len(reg["volumes"]) == 13

    m2 = json.loads(MANIFEST_V2_JSON.read_text(encoding="utf-8"))
    assert m2["total_chapters"] == 106
    assert m2["total_topics_in_manifest"] == 1297
    assert m2["student_visible_topics"] == 1249
    assert m2["student_visible_placeholders"] == 0


@pytest.mark.local_corpus
def test_deterministic_source_driven_manifest_generator(tmp_path: Path) -> None:
    out1 = tmp_path / "m1.json"
    out2 = tmp_path / "m2.json"
    m1 = generate_source_driven_manifest(REGISTRY_JSON, out1)
    m2 = generate_source_driven_manifest(REGISTRY_JSON, out2)
    assert out1.read_text(encoding="utf-8") == out2.read_text(encoding="utf-8")

    # Zero student-visible generic placeholders and zero retired grades 9/10
    grades = {s["grade_number"] for s in m1["standards"]}
    assert grades == {11, 12}
    for std in m1["standards"]:
        for subj in std["subjects"]:
            for ch in subj["chapters"]:
                for t in ch["topics"]:
                    assert " - Topic " not in t["title"]
                    assert t["student_visible"] is True


@pytest.mark.local_corpus
def test_proposed_db_integrity_zero_active_placeholders_and_retired_scope() -> None:
    assert PROPOSED_DB.exists()
    conn = sqlite3.connect(f"file:{PROPOSED_DB.as_posix()}?mode=ro", uri=True)
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        active = conn.execute("SELECT COUNT(*) FROM topics WHERE is_active = 1").fetchone()[0]
        retired = conn.execute("SELECT COUNT(*) FROM topics WHERE is_active = 0").fetchone()[0]
        ph_active = conn.execute(
            "SELECT COUNT(*) FROM topics WHERE is_active = 1 AND title LIKE ?",
            ("% - Topic %",),
        ).fetchone()[0]
        std9_10 = conn.execute(
            "SELECT COUNT(*) FROM standards WHERE grade_number IN (9, 10)"
        ).fetchone()[0]
        assert active == 1223
        assert retired == 72
        assert ph_active == 0
        assert std9_10 == 0
    finally:
        conn.close()


@pytest.mark.local_database
def test_strengthened_disposable_db_guards_and_backup_api(tmp_path: Path) -> None:
    with pytest.raises(PermissionError):
        assert_safe_disposable_target(RUNTIME_DB)
    with pytest.raises(PermissionError):
        assert_safe_disposable_target(REPO_ROOT / "edunavika.db")
    # Outside allowlisted disposable roots must also fail even with a non-protected filename
    with pytest.raises(PermissionError):
        assert_safe_disposable_target(REPO_ROOT / "random_non_allowlisted.db")

    disp = create_disposable_copy(RUNTIME_DB, tmp_path / "backup_copy.db")
    assert disp.exists()
    c = sqlite3.connect(str(disp))
    try:
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        row = c.execute(
            "SELECT id, chapter_id FROM topics WHERE title LIKE '% - Topic %' LIMIT 1"
        ).fetchone()
    finally:
        c.close()
    assert row is not None
    res = apply_curriculum_migration_disposable(
        [
            TopicMigrationProposal(
                topic_id=row[0],
                chapter_id=row[1],
                new_title="1.1 Verified Semantic Heading",
                new_description="Grounded section",
                action="REASSIGN_PLACEHOLDER",
            )
        ],
        disp,
    )
    assert res["applied_count"] == 1


@pytest.mark.local_corpus
def test_downstream_learning_engine_on_proposed_topics() -> None:
    m2 = json.loads(MANIFEST_V2_JSON.read_text(encoding="utf-8"))
    new_topic = next(
        t for t in m2["topics"] if t["semantic_status"] == "SOURCE_SECTION_VERIFIED_NEW_TOPIC"
    )
    engine = AdaptiveRevisionDecisionEngine()
    decision = engine.evaluate_decision(
        LearnerTopicState(
            learner_ref="student_v2_test",
            topic_id=new_topic["topic_id"],
            topic_title=new_topic["title"],
            completed_attempts=4,
            correct_attempts=3,
            incorrect_attempts=1,
        ),
        mode=PredictionMode.HEURISTIC_ONLY,
    )
    assert decision.topic_id == new_topic["topic_id"]
    assert decision.topic_title == new_topic["title"]
    assert decision.mode == PredictionMode.HEURISTIC_ONLY
