"""Tests for ED-CONTENT-02 staging reconciliation, validator robustness, promotion dry-run, and due revision lifecycle."""

import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend.app.domain.content.promotion_dry_run import (
    dry_run_promote_assessments,
    promote_eligible_to_disposable_db,
)
from backend.app.domain.content.scientific_validator import (
    AssessmentCandidate,
    validate_assessment_candidate,
    validate_biology_terms,
    validate_chemistry_stoichiometry,
    validate_math_sympy_equivalence,
    validate_physics_units,
)


RUNTIME_DB = Path("D:/EduNavika/data/edunavika_runtime.db")
STAGING_02_DB = Path("D:/EduNavika/data/staging/ed_content_02_staging.db")
CANDS_02_JSON = Path("D:/EduNavika/data/staging/ed_content_02_candidates.json")


@pytest.mark.local_corpus
def test_staging_reconciliation_and_canonical_mapping_integrity():
    assert STAGING_02_DB.exists()
    con = sqlite3.connect(f"file:{STAGING_02_DB}?mode=ro", uri=True)
    statuses = dict(con.execute("SELECT processing_status, COUNT(*) FROM textbook_regions GROUP BY processing_status").fetchall())
    assert statuses == {
        "AUTOMATICALLY_VALIDATED": 110,
        "RECOVERED_UNVERIFIED": 1564,
        "QUARANTINED": 1604,
        "FAILED": 8,
    }
    log_cnt = con.execute("SELECT COUNT(*) FROM ed_content_02_region_reconciliation_log").fetchone()[0]
    assert log_cnt == 196
    map_cnt = con.execute("SELECT COUNT(*) FROM ed_content_02_canonical_topic_map").fetchone()[0]
    assert map_cnt == 365
    con.close()


@pytest.mark.local_corpus
def test_revised_candidates_preserve_versions_and_zero_approvals():
    data = json.loads(CANDS_02_JSON.read_text(encoding="utf-8"))
    qs = data["assessment_candidates"]
    assert len(qs) == 80
    assert all(q["validation_passed"] is True for q in qs)
    assert all(q["human_review_state"] == "REVIEW_PENDING" for q in qs)
    assert all(q["publication_eligible"] is False for q in qs)
    v2 = [q for q in qs if q["version"] == "2.0.0"]
    assert len(v2) == 2
    assert all("v1_original_options" in q for q in v2)


def test_scientific_validator_negative_cases():
    assert validate_math_sympy_equivalence("x**2 + 1", "x**2 + 2").passed is False
    assert validate_math_sympy_equivalence("invalid(((", "x").passed is False
    assert validate_chemistry_stoichiometry({"H": 2, "O": 2}, {"H": 2, "O": 1}).passed is False
    assert validate_chemistry_stoichiometry({}, {"H": 2}).passed is False
    assert validate_physics_units("kg", {"N", "J"}).passed is False
    assert validate_biology_terms("Mitosis produces two cells.", ["meiosis"]).passed is False

    bad_num = AssessmentCandidate(
        candidate_id="bad1",
        topic_id="t1",
        grade=11,
        subject="Physics",
        question_type="NUMERICAL",
        difficulty_estimate="EASY",
        cognitive_skill_level="NUMERICAL",
        statement="Compute net force for 2 kg at 3 m/s^2.",
        options=None,
        correct_answer="not_a_number",
        solution="F=6",
        explanation="F=ma",
        misconception_tags=[],
        numerical_tolerance=-0.1,
    )
    res_num = validate_assessment_candidate(bad_num)
    assert res_num.passed is False
    assert len(res_num.reasons) >= 2

    bad_scq = AssessmentCandidate(
        candidate_id="bad2",
        topic_id="",
        grade=9,
        subject="Astronomy",
        question_type="SCQ",
        difficulty_estimate="EASY",
        cognitive_skill_level="CONCEPTUAL",
        statement="Short?",
        options={"A": "1", "B": "1", "C": "2", "D": ""},
        correct_answer="E",
        solution="",
        explanation="",
        misconception_tags=[],
    )
    res_scq = validate_assessment_candidate(bad_scq)
    assert res_scq.passed is False
    assert len(res_scq.reasons) >= 6


@pytest.mark.local_corpus
def test_promotion_dry_run_rollback_and_idempotency(tmp_path):
    data = json.loads(CANDS_02_JSON.read_text(encoding="utf-8"))
    qs = data["assessment_candidates"]

    # Dry-run against protected runtime rejects all 80 unapproved drafts
    rep_rt = dry_run_promote_assessments(qs, RUNTIME_DB)
    assert rep_rt.eligible_count == 0
    assert rep_rt.rejected_count == 80

    # Clone runtime to disposable DB in tmp_path
    disp_db = tmp_path / "disposable_promo.db"
    src = sqlite3.connect(f"file:{RUNTIME_DB}?mode=ro", uri=True)
    dst = sqlite3.connect(str(disp_db))
    src.backup(dst)
    src.close()
    dst.close()

    # Create 2 synthetic test-only approved+cleared items and 1 forbidden item
    c_ok1 = {**qs[0], "candidate_id": "test_promo_1", "human_review_state": "SCIENTIFICALLY_APPROVED", "rights_state": "ORIGINAL_CLEARED", "publication_eligible": True}
    c_ok2 = {**qs[1], "candidate_id": "test_promo_2", "human_review_state": "SCIENTIFICALLY_APPROVED", "rights_state": "ORIGINAL_CLEARED", "publication_eligible": True}
    c_forb = {**qs[2], "candidate_id": "test_promo_forb", "human_review_state": "SCIENTIFICALLY_APPROVED", "rights_state": "FORBIDDEN", "publication_eligible": True}

    # Simulated mid-transaction failure rolls back c_ok1 cleanly
    with pytest.raises(RuntimeError):
        promote_eligible_to_disposable_db([c_ok1, c_ok2, c_forb], disp_db, simulate_failure_after_first=True)
    con = sqlite3.connect(str(disp_db))
    assert con.execute("SELECT COUNT(*) FROM mcq_questions").fetchone()[0] == 0
    con.close()

    # Successful promotion inserts 2, rejects forbidden
    res = promote_eligible_to_disposable_db([c_ok1, c_ok2, c_forb], disp_db)
    assert res == {"inserted": 2, "rejected": 1}

    # Idempotent re-run rejects already-promoted IDs
    res2 = promote_eligible_to_disposable_db([c_ok1, c_ok2], disp_db)
    assert res2 == {"inserted": 0, "rejected": 2}


def test_due_revision_completion_and_idempotency(client, db_session, seed_data, student_auth_headers):
    from backend.app.models import (
        LearningEvent,
        RevisionCompletionState,
        RevisionPlan,
    )

    sp = seed_data["student_profile"]
    tid = seed_data["topic"].id

    plan = RevisionPlan(
        id=str(uuid.uuid4()),
        student_id=sp.id,
        topic_id=tid,
        recommended_revision_at=datetime.now(timezone.utc) - timedelta(hours=2),
        priority="HIGH",
        completion_state=RevisionCompletionState.PENDING,
    )
    db_session.add(plan)
    db_session.commit()

    headers = student_auth_headers

    # 1. Due revision appears in queue
    r_queue = client.get(f"/api/v1/students/{sp.id}/revision-plan", headers=headers)
    assert r_queue.status_code == 200
    assert len(r_queue.json()) == 1

    # 2. Complete due revision + duplicate idempotency replay
    idem = f"rev-idem-{uuid.uuid4().hex[:8]}"
    payload = {
        "student_id": sp.id,
        "topic_id": tid,
        "score": 85.0,
        "correctness": True,
        "response_time_ms": 6000,
        "idempotency_key": idem,
    }
    r1 = client.post("/api/v1/adaptive/revision-outcome", json=payload, headers=headers)
    assert r1.status_code == 200
    r2 = client.post("/api/v1/adaptive/revision-outcome", json=payload, headers=headers)
    assert r2.status_code == 200

    # Verify exactly 1 REVISION event persisted (idempotent!)
    ev_cnt = db_session.query(LearningEvent).filter(LearningEvent.student_id == sp.id).count()
    assert ev_cnt == 1
