import json
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.core.security import create_access_token
from backend.app.domain.enums import UserRole
from backend.app.main import app
from backend.app.models import LearningEvent, MCQQuestion, Standard, StudentProfile, User

ROOT = Path(__file__).resolve().parents[2]


def test_revision_outcome_and_complete_assessment_prevent_client_score_manipulation(
    client, db_session, active_science_curriculum_factory
):
    curr = active_science_curriculum_factory()
    topic = next(iter(curr["topics"].values()))

    email = f"pilot03_{uuid.uuid4().hex[:8]}@edunavika.local"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "PilotPassword123!",
            "name": "Pilot 03 Student",
            "role": "STUDENT",
            "grade_level": 11,
            "board": "CBSE",
            "target_exam": "JEE_MAIN",
            "preferred_language": "en",
        },
    )
    assert reg.status_code in (200, 201), reg.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "PilotPassword123!"})
    assert login.status_code == 200, login.text
    login_data = login.json()
    user_id = login_data["user"]["id"]
    student = db_session.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    assert student is not None

    mcq = MCQQuestion(
        id=str(uuid.uuid4()),
        topic_id=topic.id,
        question_text="What is the SI unit of orbital energy?",
        option_a="Joule",
        option_b="Watt",
        option_c="Newton",
        option_d="Pascal",
        correct_option="A",
        explanation="Energy is measured in Joules.",
        difficulty="EASY",
        status="DRAFT",
        language="en",
    )
    db_session.add(mcq)
    db_session.commit()

    headers = {"Authorization": f"Bearer {login_data['access_token']}"}
    csrf = client.cookies.get("csrf_token") or login_data.get("csrf_token")
    if csrf:
        headers["X-CSRF-Token"] = csrf

    # 1. Client tries to spoof score=100, correctness=True on a wrong answer B
    r_ver = client.post(
        "/api/v1/adaptive/revision-outcome",
        headers=headers,
        json={
            "student_id": student.id,
            "topic_id": topic.id,
            "score": 100.0,
            "correctness": True,
            "question_id": mcq.id,
            "selected_answer": "B",
            "idempotency_key": f"p03-ver-{uuid.uuid4().hex[:6]}",
        },
    )
    assert r_ver.status_code == 200
    body_ver = r_ver.json()
    assert body_ver["telemetry_trust"] == "SERVER_VERIFIED"
    assert body_ver["research_eligible"] is False
    assert body_ver["research_exclusion_reason"] == "MISSING_OR_INVALID_TIMING"
    assert body_ver["lifecycle_update"]["retrieval_success"] is False

    ev = db_session.query(LearningEvent).filter_by(id=body_ver["event_id"]).one()
    assert ev.score == 0.0
    assert ev.correctness is False

    # 2. Legacy client-reported call without question_id is quarantined from research
    r_unver = client.post(
        "/api/v1/adaptive/revision-outcome",
        headers=headers,
        json={
            "student_id": student.id,
            "topic_id": topic.id,
            "score": 95.0,
            "correctness": True,
            "idempotency_key": f"p03-unver-{uuid.uuid4().hex[:6]}",
        },
    )
    assert r_unver.status_code == 200
    body_unver = r_unver.json()
    assert body_unver["telemetry_trust"] == "CLIENT_REPORTED_UNVERIFIED"
    assert body_unver["research_eligible"] is False

    # 3. complete-assessment rejects correct_answers > total_questions and overrides spoofed score
    r_bad = client.post(
        "/api/v1/adaptive/complete-assessment",
        headers=headers,
        json={
            "student_id": student.id,
            "topic_id": topic.id,
            "score": 100.0,
            "total_questions": 5,
            "correct_answers": 6,
        },
    )
    assert r_bad.status_code == 422

    r_norm = client.post(
        "/api/v1/adaptive/complete-assessment",
        headers=headers,
        json={
            "student_id": student.id,
            "topic_id": topic.id,
            "score": 99.0,
            "total_questions": 5,
            "correct_answers": 2,
        },
    )
    assert r_norm.status_code == 200
    norm_body = r_norm.json()
    assert norm_body["score"] == 40.0
    assert norm_body["research_eligible"] is False
    assert norm_body["revision_required"] is True


def validate_ed_pilot_03_research_bank(bank_path: Path, *, required: bool = False) -> dict:
    """Validate the ED-PILOT-03 local research bank under an explicit availability policy."""
    if not bank_path.exists():
        msg = (
            f"ED-PILOT-03 research bank artifact missing: {bank_path} "
            "(git-ignored under .gitignore:64 data/*)."
        )
        if required:
            raise FileNotFoundError(msg)
        pytest.skip(msg)

    bank = json.loads(bank_path.read_text(encoding="utf-8"))
    required_keys = {"status", "publication_eligible", "psychometrically_calibrated", "summary", "items", "within_skill_retention_pairs"}
    missing = required_keys - set(bank.keys())
    if missing:
        raise ValueError(f"ED-PILOT-03 research bank missing required keys: {sorted(missing)}")

    assert bank["status"] == "DRAFT"
    assert bank["publication_eligible"] is False
    assert bank["psychometrically_calibrated"] is False
    assert bank["summary"]["total_skills"] == 8
    assert bank["summary"]["total_items"] == 120
    assert bank["summary"]["total_retention_pairs"] == 24
    assert bank["summary"]["validation_passed_count"] == 120
    assert bank["summary"]["human_reviewed_count"] == 0
    assert bank["summary"]["rights_cleared_count"] == 0
    assert bank["summary"]["unique_stem_hashes"] == 120
    assert bank["summary"]["max_pairwise_jaccard_similarity"] < 0.75

    item_map = {x["candidate_id"]: x for x in bank["items"]}
    for pair in bank["within_skill_retention_pairs"]:
        acq = item_map[pair["acquisition_candidate_id"]]
        fol = item_map[pair["followup_candidate_id"]]
        assert acq["topic_id"] == fol["topic_id"] == pair["topic_id"]
        assert acq["target_round"] == "R3"
        assert fol["target_round"] == "R4"
        assert pair["psychometrically_calibrated"] is False
    return bank


def test_ed_pilot_03_research_bank_integrity():
    import os

    bank_path = ROOT / "data" / "staging" / "ed_pilot_03_research_bank.json"
    required = os.getenv("EDUNAVIKA_REQUIRE_RESEARCH_FIXTURES", "0") == "1"
    validate_ed_pilot_03_research_bank(bank_path, required=required)
