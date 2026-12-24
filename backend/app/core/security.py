from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Sequence, Union
import bcrypt
import jwt
from backend.app.core.config import settings

ALLOWED_JWT_ALGORITHMS = ("HS256",)


def _get_validated_jwt_algorithm() -> str:
    alg = (settings.ALGORITHM or "").strip().upper()
    if alg not in ALLOWED_JWT_ALGORITHMS:
        raise ValueError(f"Unsupported JWT algorithm configured: {settings.ALGORITHM!r}")
    return alg
def create_access_token(
    subject: Union[str, Any],
    expires_delta: Optional[timedelta] = None,
    session_id: Optional[str] = None,
    token_version: Optional[int] = 1,
) -> str:
    now_utc = datetime.now(timezone.utc)
    if expires_delta:
        expire = now_utc + expires_delta
    else:
        expire = now_utc + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode = {
        "exp": expire,
        "iat": now_utc,
        "sub": str(subject),
        "v": int(token_version) if token_version is not None else 1,
    }
    if session_id:
        to_encode["sid"] = str(session_id)
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=_get_validated_jwt_algorithm())
    return encoded_jwt


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8")[:72],
            hashed_password.encode("utf-8")
        )
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8")[:72], salt).decode("utf-8")


from fastapi import Depends, HTTPException, status

from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from backend.app.core.database import get_db

security_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    db: Session = Depends(get_db),
):
    """
    Authenticates request via Bearer JWT token.
    Validates cryptographic signature, expiration, user status, user token_version,
    and bound session revocation state.
    Raises 401 if token is missing, invalid, expired, or revoked.
    """
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Missing Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    try:
        alg = _get_validated_jwt_algorithm()
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[alg],
            options={"require": ["exp"], "verify_signature": True, "verify_exp": True},
        )
        user_id = payload.get("sub")
        if not user_id or not isinstance(user_id, str) or not user_id.strip():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload. Missing subject claim.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token_version = payload.get("v")
        if token_version is None or isinstance(token_version, bool) or not isinstance(token_version, int):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing required security version claim.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        session_id = payload.get("sid")
        if not session_id or not isinstance(session_id, str) or not session_id.strip():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing required session identifier claim.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        import uuid
        try:
            canonical_sid = str(uuid.UUID(session_id.strip()))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: malformed session identifier claim.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials. Token expired or invalid signature.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    from backend.app.models.core_models import User
    from backend.app.models.auth_models import AuthSession
    from backend.app.services.authentication_service import _ensure_utc

    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user account not found or deactivated.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 1. Global revocation check: compare token version with user.token_version
    user_version = getattr(user, "token_version", 1) or 1
    if token_version != user_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 2. Strict Bound Session Existence & State Validation (Findings L2 & L3)
    auth_session = db.query(AuthSession).filter(AuthSession.id == canonical_sid).first()
    if not auth_session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session does not exist or has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if auth_session.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session user mismatch: session does not belong to authenticated user.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if auth_session.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if _ensure_utc(auth_session.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def get_current_reviewer(
    current_user = Depends(get_current_user),
):
    """
    Enforces server-side role-based authorization for question review.
    Permits TEACHER, ADMIN, and REVIEWER roles.
    Rejects STUDENT and unauthorized callers with 403 Forbidden.
    """
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() not in ("TEACHER", "ADMIN", "REVIEWER"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: User with role '{role_val}' is not authorized to perform question review.",
        )
    return current_user


def get_current_teacher(
    current_user = Depends(get_current_user),
):
    """
    Enforces server-side role-based authorization for teacher operations.
    Permits TEACHER and ADMIN roles.
    """
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() not in ("TEACHER", "ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: User with role '{role_val}' does not have teacher privileges.",
        )
    return current_user


def get_current_admin(
    current_user = Depends(get_current_user),
):
    """
    Enforces server-side role-based authorization for administrative operations.
    Permits only ADMIN role.
    """
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: User with role '{role_val}' does not have administrator privileges.",
        )
    return current_user


def get_current_student(
    current_user = Depends(get_current_user),
):
    """
    Ensures caller is an authenticated user (STUDENT, TEACHER, or ADMIN).
    Note: All student-resource endpoints pair this with verify_student_ownership(),
    resolve_authorized_student_id(), or get_authorized_attempt() which enforce
    strict resource ownership (ADMIN oversight allowed; TEACHER default-deny).
    """
    return current_user


def verify_teacher_ownership(
    current_user: Any,
    teacher_profile: Any,
    action_description: str = "access this teacher resource",
) -> None:
    """
    Horizontal Authorization Guard for Teacher-Owned Resources:
    - ADMIN: permitted for explicit administrative oversight.
    - TEACHER: permitted only when teacher_profile.user_id == current_user.id.
    """
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() == "ADMIN":
        return
    if teacher_profile is not None and teacher_profile.user_id == current_user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"Access denied: You are not authorized to {action_description}.",
    )


def verify_institution_membership(
    current_user: Any,
    db: Session,
    institution_id: str,
    allowed_roles: Optional[Sequence[str]] = None,
) -> Any:
    """
    Tenant isolation guard:
    - Platform ADMIN is permitted for cross-tenant administration.
    - Other users must hold an active InstitutionMembership for `institution_id`
      (and match `allowed_roles` if specified).
    """
    from backend.app.models.institutional_models import Institution, InstitutionMembership

    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() == "ADMIN":
        return None

    inst = db.query(Institution).filter(Institution.id == institution_id, Institution.is_active == True).first()
    if not inst:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Institution is inactive or unavailable.",
        )

    membership = (
        db.query(InstitutionMembership)
        .filter(
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.user_id == current_user.id,
            InstitutionMembership.is_active == True,
        )
        .first()
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Active institutional membership required for this institution.",
        )
    if allowed_roles is not None and membership.institutional_role not in set(allowed_roles):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Insufficient institutional role permissions.",
        )
    return membership


def verify_institution_admin(
    current_user: Any,
    db: Session,
    institution_id: str,
) -> Any:
    """Require platform ADMIN or active INSTITUTION_ADMIN membership for `institution_id`."""
    return verify_institution_membership(
        current_user,
        db,
        institution_id=institution_id,
        allowed_roles=("INSTITUTION_ADMIN",),
    )


def verify_teacher_cohort_access(
    current_user: Any,
    db: Session,
    *,
    student_id: str,
    subject_id: Optional[str] = None,
    topic_id: Optional[str] = None,
    institution_id: Optional[str] = None,
) -> Any:
    """
    Cohort & subject-scoped teacher authorization guard:
    - Platform ADMIN is permitted.
    - TEACHER must hold an active InstitutionMembership AND an active TeacherAssignment
      matching an ACTIVE StudentEnrollment for `student_id` in the same institution
      (and matching `subject_id` / topic's subject when provided).
    - Independent students without active institutional enrollment are protected from teacher access.
    """
    from backend.app.models.core_models import TeacherProfile
    from backend.app.models.curriculum_models import Chapter, Topic
    from backend.app.models.institutional_models import (
        AcademicYear,
        ClassSection,
        Institution,
        InstitutionMembership,
        StudentEnrollment,
        TeacherAssignment,
    )

    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() == "ADMIN":
        return None

    teacher = db.query(TeacherProfile).filter(TeacherProfile.user_id == current_user.id).first()
    if not teacher:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Teacher profile required.",
        )

    resolved_subject_id = subject_id
    if resolved_subject_id is None and topic_id is not None:
        topic = db.query(Topic).filter(Topic.id == topic_id).first()
        if topic:
            ch = db.query(Chapter).filter(Chapter.id == topic.chapter_id).first()
            if ch:
                resolved_subject_id = ch.subject_id

    enr_query = db.query(StudentEnrollment).filter(
        StudentEnrollment.student_id == student_id,
        StudentEnrollment.status == "ACTIVE",
    )
    if institution_id:
        enr_query = enr_query.filter(StudentEnrollment.institution_id == institution_id)
    enrollments = enr_query.all()
    if not enrollments:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Student has no active cohort enrollment.",
        )

    for enr in enrollments:
        inst_ok = (
            db.query(Institution.id)
            .filter(Institution.id == enr.institution_id, Institution.is_active == True)
            .first()
        )
        sec_ok = (
            db.query(ClassSection.id)
            .join(AcademicYear, AcademicYear.id == ClassSection.academic_year_id)
            .filter(
                ClassSection.id == enr.section_id,
                ClassSection.institution_id == enr.institution_id,
                ClassSection.is_active == True,
                AcademicYear.is_active == True,
            )
            .first()
        )
        if not inst_ok or not sec_ok:
            continue

        membership = (
            db.query(InstitutionMembership)
            .filter(
                InstitutionMembership.institution_id == enr.institution_id,
                InstitutionMembership.user_id == current_user.id,
                InstitutionMembership.is_active == True,
            )
            .first()
        )
        if not membership:
            continue

        assign_q = db.query(TeacherAssignment).filter(
            TeacherAssignment.institution_id == enr.institution_id,
            TeacherAssignment.teacher_id == teacher.id,
            TeacherAssignment.section_id == enr.section_id,
            TeacherAssignment.is_active == True,
        )
        if resolved_subject_id is not None:
            assign_q = assign_q.filter(TeacherAssignment.subject_id == resolved_subject_id)
        assignment = assign_q.first()
        if assignment:
            return assignment

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied: Teacher is not assigned to this student's active section or subject.",
    )


def verify_student_ownership(
    current_user: Any,
    target_student_id: str,
    db: Session,
) -> None:
    """
    Horizontal Authorization Guard:
    Ensures that a student can only access their own profile, learning events,
    adaptive practice, attempts, and assessments.
    - ADMIN: permitted for explicit administrative oversight.
    - TEACHER: denied by default because no verified teacher-to-student cohort
      assignment relationship exists in the current schema.
    """
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() == "ADMIN":
        return

    # Direct user ID match
    if current_user.id == target_student_id:
        return

    # Check student profile ID match
    from backend.app.models.core_models import StudentProfile
    profile = db.query(StudentProfile).filter(
        StudentProfile.user_id == current_user.id,
        StudentProfile.id == target_student_id
    ).first()
    if profile:
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied: You are not authorized to access another student's private learning records.",
    )


def resolve_authorized_student_id(
    current_user: Any,
    target_student_id: Optional[str],
    db: Session,
) -> str:
    """
    Centralized Student Identity & Ownership Resolution:
    - Enforces verify_student_ownership when target_student_id is provided.
    - For STUDENT callers, resolves and returns their authoritative StudentProfile.id
      so client-supplied identifiers can never override authenticated identity.
    - For TEACHER/ADMIN callers, returns target_student_id (or raises 400 if omitted).
    """
    if target_student_id:
        verify_student_ownership(current_user, target_student_id, db)

    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() == "ADMIN":
        if not target_student_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="student_id is required for admin requests.",
            )
        return target_student_id

    from backend.app.models.core_models import StudentProfile
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if profile:
        return profile.id
    return target_student_id or current_user.id


def get_authorized_attempt(
    attempt_id: str,
    current_user: Any,
    db: Session,
):
    """
    Retrieves an Attempt enforcing student ownership at the database-query level.
    - TEACHER/ADMIN: can retrieve any existing attempt by ID.
    - STUDENT: queries Attempt joined/filtered by the authenticated student's StudentProfile.id,
      returning 404 if not found or owned by another student (preventing existence leakage).
    """
    from backend.app.models.assessment_models import Attempt
    from backend.app.models.core_models import StudentProfile

    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() == "ADMIN":
        attempt = db.query(Attempt).filter(Attempt.id == attempt_id).first()
    else:
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
        if not profile:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attempt not found")
        attempt = (
            db.query(Attempt)
            .filter(Attempt.id == attempt_id, Attempt.student_id == profile.id)
            .first()
        )

    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attempt not found")
    return attempt


def verify_curriculum_standard_access(
    current_user: Any,
    db: Session,
    standard_id: Optional[str] = None,
    exam_code: Optional[str] = None,
    chapter_id: Optional[str] = None,
) -> None:
    """
    Standard & Curriculum Isolation Guard:
    Enforces Class 10 vs Class 11/12 boundaries based on authoritative database enrollment.
    - Class 10 users cannot access JEE/NEET competitive exams or Class 11/12 curricula.
    - Class 11/12 users access curriculum according to their enrolled standard.
    - Teachers and Admins have institutional access across standards.
    """
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() in ("TEACHER", "ADMIN", "REVIEWER"):
        return

    from backend.app.domain.product_scope import ProductScopePolicy
    from backend.app.models.core_models import StudentProfile
    from backend.app.models.curriculum_models import Standard, Chapter, Subject

    profile = db.query(StudentProfile).filter(
        (StudentProfile.user_id == current_user.id) | (StudentProfile.id == current_user.id)
    ).first()

    grade_number = None
    if profile and profile.standard_id:
        std = db.query(Standard).filter(Standard.id == profile.standard_id).first()
        if std and std.grade_number:
            grade_number = std.grade_number

    # Reject out-of-scope / legacy Class 10 / unassigned profiles from active competitive/Std 11-12 workflows
    if not ProductScopePolicy.is_supported_grade(grade_number):
        if exam_code and exam_code.upper() in ("JEE_MAIN", "JEE_ADVANCED", "NEET_UG"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Profile correction required: '{exam_code}' is restricted to Standards 11 and 12 Science. "
                    "Please update your academic standard in onboarding."
                ),
            )
        if standard_id:
            target_std = db.query(Standard).filter(Standard.id == standard_id).first()
            if target_std and target_std.grade_number in (11, 12):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        f"Profile correction required: update your academic standard to Standard 11 or 12 "
                        f"before accessing Standard {target_std.grade_number} curriculum."
                    ),
                )
        if chapter_id:
            chap = db.query(Chapter).filter(Chapter.id == chapter_id).first()
            if chap and chap.subject_id:
                subj = db.query(Subject).filter(Subject.id == chap.subject_id).first()
                if subj and subj.standard_id:
                    c_std = db.query(Standard).filter(Standard.id == subj.standard_id).first()
                    if c_std and c_std.grade_number in (11, 12):
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail=(
                                f"Profile correction required: update your academic standard to Standard 11 or 12 "
                                f"before accessing Standard {c_std.grade_number} chapters."
                            ),
                        )
