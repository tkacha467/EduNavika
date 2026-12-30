import pytest
"""Tests for ED-CONTENT-01 scientific validators, assessment quality gates, review lifecycle, and RAG isolation."""

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.app.domain.content.scientific_validator import (
    AssessmentCandidate,
    validate_assessment_candidate,
    validate_biology_terms,
    validate_chemistry_stoichiometry,
    validate_math_sympy_equivalence,
    validate_physics_units,
)
from backend.app.retrieval import DenseRetriever, NumpyVectorStore
from backend.app.retrieval.embeddings.hash_embedding import LocalHashEmbeddingModel


def test_subject_specific_scientific_validators():
    assert validate_math_sympy_equivalence("diff(x**3, x)", "3*x**2").passed is True
    assert validate_math_sympy_equivalence("diff(x**3, x)", "3*x").passed is False

    assert validate_chemistry_stoichiometry({"H": 4, "O": 2}, {"H": 4, "O": 2}).passed is True
    assert validate_chemistry_stoichiometry({"H": 4, "O": 2}, {"H": 2, "O": 1}).passed is False

    assert validate_physics_units("N", {"N", "J", "V"}).passed is True
    assert validate_physics_units("", {"N", "J", "V"}).passed is False

    assert validate_biology_terms("DNA replication is semi-conservative.", ["DNA", "semi-conservative"]).passed is True
    assert validate_biology_terms("Lipids store energy.", ["DNA"]).passed is False


def test_assessment_quality_gates_reject_invalid_and_duplicates():
    seen = set()
    valid = AssessmentCandidate(
        candidate_id="q1",
        topic_id="t1",
        grade=11,
        subject="Physics",
        question_type="SCQ",
        difficulty_estimate="EASY",
        cognitive_skill_level="APPLICATION",
        statement="A 2 kg mass accelerates at 3 m/s^2. Calculate net force.",
        options={"A": "6 N", "B": "5 N", "C": "1.5 N", "D": "9 N"},
        correct_answer="A",
        solution="F = m*a = 2 * 3 = 6 N.",
        explanation="Newton's second law.",
        misconception_tags=["unit_error"],
    )
    assert validate_assessment_candidate(valid, seen).passed is True
    # Duplicate stem rejected
    assert validate_assessment_candidate(valid, seen).passed is False

    # Duplicate options rejected
    dup_opt = AssessmentCandidate(**{**valid.__dict__, "candidate_id": "q2", "statement": "Unique stem for duplicate option check?", "options": {"A": "6 N", "B": "6 N", "C": "1 N", "D": "2 N"}})
    assert validate_assessment_candidate(dup_opt).passed is False

    # Retired grade 10 rejected
    g10 = AssessmentCandidate(**{**valid.__dict__, "candidate_id": "q3", "grade": 10, "statement": "Unique stem for retired grade check?"})
    assert validate_assessment_candidate(g10).passed is False

    # Draft marked publication_eligible rejected
    pub = AssessmentCandidate(**{**valid.__dict__, "candidate_id": "q4", "publication_eligible": True, "statement": "Unique stem for pub check?"})
    assert validate_assessment_candidate(pub).passed is False


@pytest.mark.local_corpus
def test_staged_pilot_artifacts_have_zero_live_promotion():
    path = Path("D:/EduNavika/data/staging/ed_content_01_candidates.json")
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data["learning_contents"]) == 24
    assert len(data["assessment_candidates"]) == 80
    assert len(data["delayed_retention_pairs"]) == 8
    assert all(lc["publication_eligible"] is False for lc in data["learning_contents"])
    assert all(q["publication_eligible"] is False for q in data["assessment_candidates"])


def test_isolated_rag_indexing_enforces_quarantine_and_grade_filter(tmp_path):
    embedder = LocalHashEmbeddingModel(dimension=64)
    store = NumpyVectorStore(dimension=64)
    retriever = DenseRetriever(embedding_model=embedder, vector_store=store)
    docs = [
        "Newton's second law F = m*a in Standard 11 Physics.",
        "Quarantined unverified formula [FORMULA_UNVERIFIED].",
    ]
    meta = [
        {"chunk_id": "p_ok_11", "grade": 11, "subject": "Physics", "quarantined": False},
        {"chunk_id": "p_quar", "grade": 11, "subject": "Physics", "quarantined": True},
    ]
    retriever.add(docs, meta)
    hits = retriever.search("Newton's second law force mass acceleration", top_k=2, filters={"grade": 11, "quarantined": False})
    assert len(hits) == 1
    assert hits[0]["chunk_id"] == "p_ok_11"
