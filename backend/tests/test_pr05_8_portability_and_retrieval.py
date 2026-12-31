"""PR-05.8 Canonical Curriculum, Dataset Portability & Grounded Retrieval Tests."""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from backend.app.domain.curriculum.dataset_portability import (
    build_portable_dataset_bundle,
    resolve_portable_path,
    to_portable_path,
    validate_canonical_manifest_portability,
)
from backend.app.domain.enums import ContentType
from backend.app.ingestion import batch_staging_service
from backend.app.models.curriculum_models import Chapter, LearningContent, Standard, Subject, Topic
from backend.app.schemas.retrieval import RetrievalSearchRequest
from backend.app.services.curriculum_retrieval import CurriculumRetrievalService


def test_pr05_8_portable_paths_and_traversal_guard(tmp_path):
    repo = tmp_path / "repo"
    (repo / "data/demo").mkdir(parents=True)
    sample = repo / "data/demo/sample.db"
    sample.write_bytes(b"ok")

    rel = to_portable_path(sample, repo)
    assert rel == "data/demo/sample.db"
    assert resolve_portable_path(rel, repo) == sample.resolve()

    with pytest.raises(ValueError):
        resolve_portable_path("../../outside.db", repo)


def test_pr05_8_batch_staging_service_has_no_hardcoded_drive_paths():
    src = inspect.getsource(batch_staging_service)
    assert "D:/EduNavika" not in src
    assert "D:\\EduNavika" not in src


@pytest.mark.local_corpus
def test_pr05_8_canonical_manifest_portability_and_bundle():
    manifest_path = Path(__file__).resolve().parents[2] / "data/curriculum/canonical_curriculum_manifest_v2.json"
    if not manifest_path.exists():
        pytest.skip(f"Real corpus manifest absent in this workspace: {manifest_path}")
    res = validate_canonical_manifest_portability()
    assert res["valid"] is True
    assert res["duplicate_uuids_count"] == 0
    assert res["std9_10_topics_count"] == 0
    assert res["visible_placeholders_count"] == 0
    assert res["total_topics"] == 1297

    bundle = build_portable_dataset_bundle()
    assert len(bundle["assets"]) == 2
    assert all(a["exists"] and a["sha256"] for a in bundle["assets"])


def test_pr05_8_grounded_retrieval_enforces_scope_and_citations(db_session):
    std11 = Standard(name="Standard 11", grade_number=11, is_active=True)
    db_session.add(std11)
    db_session.flush()
    subj = Subject(standard_id=std11.id, name="Physics", code="PHY11", is_active=True)
    db_session.add(subj)
    db_session.flush()
    chap = Chapter(subject_id=subj.id, chapter_number=1, title="Laws of Motion", is_active=True)
    db_session.add(chap)
    db_session.flush()
    topic = Topic(chapter_id=chap.id, topic_order=1, title="Newton Second Law", is_active=True)
    db_session.add(topic)
    db_session.flush()

    lc = LearningContent(
        topic_id=topic.id,
        content_type=ContentType.TEXT,
        title="Newton Second Law",
        content_text="Newton's second law states that net force equals rate of change of linear momentum, F = ma.",
        source_document="Std11_Physics_Ch5.pdf",
        source_page=94,
    )
    lc2 = LearningContent(
        topic_id=topic.id,
        content_type=ContentType.TEXT,
        title="Circular Motion",
        content_text="Uniform circular motion involves centripetal acceleration directed toward the center of curvature.",
        source_document="Std11_Physics_Ch5.pdf",
        source_page=102,
    )
    db_session.add_all([lc, lc2])
    db_session.commit()

    # Valid Std 11 grounded hit
    res_ok = CurriculumRetrievalService.search_grounded(
        db_session,
        RetrievalSearchRequest(query="Newton second law force momentum", topic_id=topic.id, top_k=3),
        requested_standard=11,
        requested_subject="Physics",
    )
    assert res_ok["sufficient"] is True
    assert lc.id in res_ok["supplied_chunk_ids"]
    assert res_ok["hits"][0]["source_document"] == "Std11_Physics_Ch5.pdf"
    assert res_ok["hits"][0]["source_page"] == 94

    # Retired Std 10 must safely abstain
    res_std10 = CurriculumRetrievalService.search_grounded(
        db_session,
        RetrievalSearchRequest(query="Newton second law", top_k=3),
        requested_standard=10,
    )
    assert res_std10["sufficient"] is False
    assert res_std10["abstention_message"] == "INSUFFICIENT_CONTEXT"

    # Unrelated query must safely abstain
    res_miss = CurriculumRetrievalService.search_grounded(
        db_session,
        RetrievalSearchRequest(query="mitochondria photosynthesis chlorophyll", topic_id=topic.id, top_k=3),
        requested_standard=11,
        requested_subject="Physics",
    )
    assert res_miss["sufficient"] is False
    assert res_miss["abstention_message"] == "INSUFFICIENT_CONTEXT"

    # Std 11 chunk must NOT be relabeled or returned when Std 12 is requested
    res_wrong_std = CurriculumRetrievalService.search_grounded(
        db_session,
        RetrievalSearchRequest(query="Newton second law force momentum", topic_id=topic.id, top_k=3),
        requested_standard=12,
        requested_subject="Physics",
    )
    assert res_wrong_std["sufficient"] is False
    assert res_wrong_std["hits"] == []
