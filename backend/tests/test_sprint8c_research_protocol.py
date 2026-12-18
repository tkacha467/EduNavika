"""
Sprint 8C: Research Protocol Integrity, Consent/Guardian/Assent/Expiry Authorization,
Protocol Version Binding, Academic Gates, and Research Data Isolation Tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus, UserRole
from backend.app.domain.longitudinal.state_machine import ConsentStatus, GuardianAuthorizationStatus
from backend.app.domain.prediction.longitudinal_pipeline import LongitudinalObservationBuilder
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.core_models import StudentProfile, User
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.institutional_models import AcademicYear, ClassSection, Institution, StudentEnrollment
from backend.app.models.longitudinal_models import ResearchApprovalRecord, ResearchPseudonym
from backend.app.services.longitudinal_service import LongitudinalAssessmentService, LongitudinalValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]


def _setup_curriculum_and_student(db_session):
    std = Standard(grade_number=10, name=f"Std 10 {uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(std)
    db_session.flush()
    subj = Subject(standard_id=std.id, name="Science", code=f"SCI-{uuid.uuid4().hex[:4]}", is_active=True)
    db_session.add(subj)
    db_session.flush()
    ch = Chapter(subject_id=subj.id, chapter_number=1, title="Chemical Reactions", is_active=True)
    db_session.add(ch)
    db_session.flush()
    top = Topic(chapter_id=ch.id, topic_order=1, title="Equations", is_active=True)
    db_session.add(top)
    db_session.flush()

    stu_u = User(
        id=str(uuid.uuid4()),
        name="Research Student",
        email=f"res_stu_{uuid.uuid4().hex[:5]}@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )
    rev_u = User(
        id=str(uuid.uuid4()),
        name="Reviewer",
        email=f"res_rev_{uuid.uuid4().hex[:5]}@example.com",
        hashed_password="x",
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db_session.add_all([stu_u, rev_u])
    db_session.flush()
    sp = StudentProfile(id=str(uuid.uuid4()), user_id=stu_u.id, standard_id=std.id)
    db_session.add(sp)
    db_session.commit()
    return std, subj, top, stu_u, sp, rev_u


def _seed_approved_questions(db_session, *, topic_id: str, reviewer_id: str, count: int = 20, approved: bool = True):
    now = datetime.now(timezone.utc)
    for i in range(count):
        db_session.add(
            MCQQuestion(
                id=str(uuid.uuid4()),
                topic_id=topic_id,
                question_text=f"Protocol Q{i}: conservation law check?",
                option_a="Yes",
                option_b="No",
                option_c="Maybe",
                option_d="None",
                correct_option=OptionKey.A,
                explanation="Mass is conserved.",
                difficulty=QuestionDifficulty.EASY,
                status=QuestionStatus.APPROVED if approved else QuestionStatus.DRAFT,
                language="en",
                formal_assessment_eligible=approved,
                reviewer_id=reviewer_id if approved else None,
                reviewed_at=now if approved else None,
            )
        )
    db_session.commit()


def test_sprint8c_migration_k7f8a9b0c1d2_upgrade_and_downgrade(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "sprint8c_mig.db"
    url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setattr("backend.app.core.config.settings.DATABASE_URL", url)
    cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)

    command.upgrade(cfg, "j6e7f8a9b0c1")
    command.upgrade(cfg, "k7f8a9b0c1d2")
    eng = create_engine(url)
    cols = {c["name"] for c in inspect(eng).get_columns("research_pseudonyms")}
    assert {"minor_assent_status", "authorized_protocol_version", "consent_expires_at", "approval_expires_at"}.issubset(cols)
    eng.dispose()

    command.downgrade(cfg, "j6e7f8a9b0c1")
    eng2 = create_engine(url)
    cols2 = {c["name"] for c in inspect(eng2).get_columns("research_pseudonyms")}
    assert "minor_assent_status" not in cols2
    eng2.dispose()


def test_sprint8c_authorization_gates_and_isolation(db_session):
    std, _, top, stu_u, sp, rev_u = _setup_curriculum_and_student(db_session)
    _seed_approved_questions(db_session, topic_id=top.id, reviewer_id=rev_u.id, count=22, approved=True)

    svc = LongitudinalAssessmentService()
    proto = svc.ensure_mode_protocol(db_session, "STRICT_RESEARCH")
    now = datetime.now(timezone.utc)
    verifier = User(
        id=str(uuid.uuid4()),
        name="Verifier 8C",
        email=f"ver8c_{uuid.uuid4().hex[:6]}@example.com",
        hashed_password="x",
        role=UserRole.ADMIN,
        is_active=True,
    )
    db_session.add(verifier)
    db_session.flush()
    db_session.add(
        ResearchApprovalRecord(
            id=str(uuid.uuid4()),
            approval_ref="IRB-2026-01",
            protocol_version=proto.version,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=365),
            verification_status="VERIFIED",
            verified_by_user_id=verifier.id,
            verified_at=now,
        )
    )

    # 1. Institutional enrollment alone MUST NOT grant research consent
    inst = Institution(code=f"I8C-{uuid.uuid4().hex[:4]}", name="School 8C", board="NCERT", is_active=True)
    db_session.add(inst)
    db_session.flush()
    ay = AcademicYear(
        institution_id=inst.id,
        label="2026-27",
        starts_on=now.date(),
        ends_on=(now + timedelta(days=365)).date(),
        is_current=True,
        is_active=True,
    )
    db_session.add(ay)
    db_session.flush()
    sec = ClassSection(institution_id=inst.id, academic_year_id=ay.id, standard_id=std.id, name="10-A", is_active=True)
    db_session.add(sec)
    db_session.flush()
    db_session.add(StudentEnrollment(institution_id=inst.id, academic_year_id=ay.id, section_id=sec.id, student_id=sp.id, status="ACTIVE"))
    db_session.commit()

    with pytest.raises(LongitudinalValidationError, match="missing or withdrawn"):
        svc.create_cycle(db_session, student_id=sp.id, topic_id=top.id, protocol_version=proto.version, current_user=stu_u, require_research_consent=True)

    # 2. Unverified minor assent rejected
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-2026-01",
        minor_assent_status="PENDING",
        consent_expires_at=now + timedelta(days=90),
        approval_expires_at=now + timedelta(days=90),
        authorized_protocol_version=proto.version,
    )
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="Minor participant assent"):
        svc.verify_research_authorization(db_session, student_id=sp.id, protocol=proto, now_utc=now)

    # 3. Expired consent rejected
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-2026-01",
        minor_assent_status="VERIFIED",
        consent_expires_at=now - timedelta(seconds=1),
        approval_expires_at=now + timedelta(days=90),
        authorized_protocol_version=proto.version,
    )
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="consent has expired"):
        svc.verify_research_authorization(db_session, student_id=sp.id, protocol=proto, now_utc=now)

    # 4. Expired institutional approval rejected
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-2026-01",
        minor_assent_status="VERIFIED",
        consent_expires_at=now + timedelta(days=90),
        approval_expires_at=now - timedelta(seconds=1),
        authorized_protocol_version=proto.version,
    )
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="approval has expired"):
        svc.verify_research_authorization(db_session, student_id=sp.id, protocol=proto, now_utc=now)

    # 5. Protocol version mismatch rejected
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-2026-01",
        minor_assent_status="VERIFIED",
        consent_expires_at=now + timedelta(days=90),
        approval_expires_at=now + timedelta(days=90),
        authorized_protocol_version="v99.0-mismatch",
    )
    db_session.commit()
    with pytest.raises(LongitudinalValidationError, match="Protocol version mismatch"):
        svc.verify_research_authorization(db_session, student_id=sp.id, protocol=proto, now_utc=now)

    # 6. Full valid authorization succeeds & pseudonym isolates student PII
    rec = svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-2026-01",
        minor_assent_status="VERIFIED",
        consent_expires_at=now + timedelta(days=90),
        approval_expires_at=now + timedelta(days=90),
        authorized_protocol_version=proto.version,
    )
    db_session.commit()
    assert rec.pseudonym_id != sp.id
    assert rec.pseudonym_id != stu_u.id

    cycle = svc.create_cycle(
        db_session, student_id=sp.id, topic_id=top.id, protocol_version=proto.version, current_user=stu_u, require_research_consent=True
    )
    db_session.commit()

    # 7. Withdrawal excludes cycle from dataset eligibility
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.WITHDRAWN.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-2026-01",
    )
    db_session.commit()
    obs = LongitudinalObservationBuilder().build_observations(db_session)
    assert len(obs) == 1
    assert obs[0].grouping.pseudonym_id == rec.pseudonym_id
    assert obs[0].governance.is_research_dataset_eligible is False
    assert obs[0].governance.is_withdrawn is True
    assert cycle.id is not None


def test_sprint8c_unapproved_questions_rejected_in_strict_research(db_session):
    _, _, top, stu_u, sp, rev_u = _setup_curriculum_and_student(db_session)
    _seed_approved_questions(db_session, topic_id=top.id, reviewer_id=rev_u.id, count=22, approved=False)

    svc = LongitudinalAssessmentService()
    proto = svc.ensure_mode_protocol(db_session, "STRICT_RESEARCH")
    now = datetime.now(timezone.utc)
    verifier = User(
        id=str(uuid.uuid4()),
        name="Verifier 8C",
        email=f"ver8c_{uuid.uuid4().hex[:6]}@example.com",
        hashed_password="x",
        role=UserRole.ADMIN,
        is_active=True,
    )
    db_session.add(verifier)
    db_session.flush()
    db_session.add(
        ResearchApprovalRecord(
            id=str(uuid.uuid4()),
            approval_ref="IRB-2026-01",
            protocol_version=proto.version,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=365),
            verification_status="VERIFIED",
            verified_by_user_id=verifier.id,
            verified_at=now,
        )
    )
    svc.update_research_consent(
        db_session,
        student_id=sp.id,
        consent_status=ConsentStatus.CONSENTED.value,
        consent_version="v1.0",
        guardian_authorization_status=GuardianAuthorizationStatus.VERIFIED.value,
        institutional_approval_ref="IRB-2026-01",
        minor_assent_status="VERIFIED",
        consent_expires_at=now + timedelta(days=90),
        approval_expires_at=now + timedelta(days=90),
        authorized_protocol_version=proto.version,
    )
    db_session.commit()

    with pytest.raises(LongitudinalValidationError, match="Insufficient unseen approved items"):
        svc.create_cycle(
            db_session, student_id=sp.id, topic_id=top.id, protocol_version=proto.version, current_user=stu_u, require_research_consent=True
        )
