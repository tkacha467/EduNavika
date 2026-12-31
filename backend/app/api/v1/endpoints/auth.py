import ipaddress
import secrets
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import (
    create_access_token,
    verify_password,
    get_password_hash,
    get_current_user,
)
from backend.app.domain.product_scope import OutOfScopeGradeError, ProductScopePolicy
from backend.app.models import User, StudentProfile, Standard, UserRole
from backend.app.services.authentication_service import AuthenticationService
from backend.app.core.config import settings
from backend.app.models.auth_models import AuthSession

router = APIRouter()

CSRF_COOKIE = "edunavika_csrf"
CSRF_HEADER = "X-CSRF-Token"

# Compatibility aliases for legacy test fixtures
RESET_TOKENS = {}
_FAILED_LOGINS = {}
_FORGOT_REQUESTS = {}

def _normalize_ip(raw_ip: Optional[str]) -> Optional[str]:
    if not raw_ip:
        return None
    candidate = raw_ip.strip().strip("[]")
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def _is_trusted_proxy(peer_ip: str) -> bool:
    if not settings.TRUSTED_PROXIES:
        return False
    try:
        addr = ipaddress.ip_address(peer_ip)
    except ValueError:
        return False
    for entry in settings.TRUSTED_PROXIES:
        raw = (entry or "").strip()
        if not raw:
            continue
        try:
            if "/" in raw:
                if addr in ipaddress.ip_network(raw, strict=False):
                    return True
            elif addr == ipaddress.ip_address(raw):
                return True
        except ValueError:
            continue
    return False


def resolve_client_ip(request: Request) -> str:
    """
    Resolve and normalize client IPv4/IPv6 address safely.
    Only honors `X-Forwarded-For` when the immediate peer IP is explicitly listed
    in `settings.TRUSTED_PROXIES`; spoofed headers from untrusted peers are ignored.
    """
    peer_raw = request.client.host if request.client else None
    peer_ip = _normalize_ip(peer_raw)
    if not peer_ip:
        return "unknown"

    if _is_trusted_proxy(peer_ip):
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            # Walk right-to-left and pick the right-most valid IP that is not a trusted proxy
            for raw_part in reversed(parts):
                hop = _normalize_ip(raw_part)
                if hop and not _is_trusted_proxy(hop):
                    return hop
            # Fallback to left-most valid hop if entire chain is trusted
            for raw_part in parts:
                hop = _normalize_ip(raw_part)
                if hop:
                    return hop

    return peer_ip


def _cookie_secure() -> bool:
    return settings.ENV.lower() in {"production", "prod"}

def _csrf(request: Request, db: Session) -> AuthSession:
    origin = request.headers.get("origin")
    if origin and origin not in settings.BACKEND_CORS_ORIGINS:
        raise HTTPException(status_code=403, detail="CSRF origin validation failed.")

    cookie = request.cookies.get(CSRF_COOKIE)
    header = request.headers.get(CSRF_HEADER)
    if not cookie or not header:
        raise HTTPException(status_code=403, detail="CSRF token missing.")
    if not secrets.compare_digest(cookie, header):
        raise HTTPException(status_code=403, detail="CSRF validation failed.")

    raw_refresh = request.cookies.get("edunavika_refresh")
    if not raw_refresh:
        raise HTTPException(status_code=403, detail="Authentication session required for CSRF validation.")

    session = AuthenticationService(db).validate_csrf(raw_refresh, header)
    if not session:
        raise HTTPException(status_code=403, detail="CSRF session binding validation failed.")
    return session

def _set_auth_cookies(response: Response, refresh: str, csrf: str) -> None:
    response.set_cookie("edunavika_refresh", refresh, httponly=True, secure=_cookie_secure(), samesite="lax", max_age=60 * 60 * 24 * 30, path="/api/v1/auth")
    response.set_cookie(CSRF_COOKIE, csrf, httponly=False, secure=_cookie_secure(), samesite="lax", max_age=60 * 60 * 24 * 30, path="/")



class LoginRequest(BaseModel):
    email: str
    password: str
    role: Optional[str] = None

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    grade_number: Optional[int] = None


class UpdateStudentStandardRequest(BaseModel):
    grade_number: int


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    email: str
    token: str
    new_password: str


class ChangePasswordRequest(BaseModel):
    email: str
    current_password: str
    new_password: str


@router.post("/login", summary="User Login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):

    email = payload.email.strip().lower()
    client_ip = resolve_client_ip(request)
    lifecycle = AuthenticationService(db)
    if not lifecycle.allow_auth_attempt(
        "login",
        email,
        client_ip,
        account_limit=settings.AUTH_RATE_LIMIT_LOGIN_ACCOUNT,
        ip_limit=settings.AUTH_RATE_LIMIT_LOGIN_IP,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
    ):
        raise HTTPException(status_code=429, detail="Too many authentication attempts. Please try again later.")

    user = db.query(User).filter(User.email == email).first()

    # Constant-time-like generic error response prevents account enumeration
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password. Please verify your credentials."
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is deactivated. Please contact your system administrator."
        )

    session, refresh_token, csrf_token = lifecycle.create_session(user.id)
    db.commit()
    user_role_str = user.role.value.lower()
    token = create_access_token(
        subject=user.id,
        session_id=session.id,
        token_version=getattr(user, "token_version", 1) or 1,
    )

    # Construct user profile data
    initials = "".join([part[0].upper() for part in user.name.split() if part])[:2] or "U"

    if user_role_str in ("teacher", "reviewer", "admin"):
        user_data = {
            "id": user.id,
            "email": user.email,
            "full_name": user.name,
            "name": user.name,
            "role": user_role_str,
            "initials": initials,
            "grade": None,
            "grade_number": None,
            "in_supported_scope": True,
            "requires_profile_correction": False,
            "section": "Science",
            "school": "EduNavika Faculty Workspace",
            "subjects": "Physics, Chemistry, Mathematics & Biology",
            "is_active": user.is_active,
        }
    else:
        # Resolve authoritative student standard from database (NO Grade 10 fallback)
        profile = db.query(StudentProfile).filter(
            (StudentProfile.user_id == user.id) | (StudentProfile.id == user.id)
        ).first()

        grade_num: Optional[int] = None
        std_name: Optional[str] = None
        std_id = None
        if profile and profile.standard_id:
            std = db.query(Standard).filter(Standard.id == profile.standard_id).first()
            if std:
                grade_num = std.grade_number
                std_name = std.name or f"Standard {std.grade_number}"
                std_id = std.id

        scope_ctx = ProductScopePolicy.build_student_scope_context(grade_num)
        user_data = {
            "id": user.id,
            "email": user.email,
            "full_name": user.name,
            "name": user.name,
            "role": "student",
            "initials": initials,
            "grade": f"Grade {grade_num}" if grade_num is not None else "Unassigned",
            "grade_number": grade_num,
            "standard_id": std_id,
            "standard_name": std_name,
            "in_supported_scope": scope_ctx["in_supported_scope"],
            "requires_profile_correction": scope_ctx["requires_profile_correction"],
            "eligible_exams": scope_ctx["eligible_exams"],
            "section": profile.division if profile and profile.division else "Science",
            "school": "Higher Secondary Science",
            "roll": profile.enrollment_number if profile and profile.enrollment_number else f"STU-{user.id[:8]}",
            "joined": "Today",
            "streak": 0,
            "weeklyGoal": 0,
            "todayGoal": 0,
            "is_active": user.is_active,
        }

    from fastapi.responses import JSONResponse
    response = JSONResponse(
        content={
            "success": True,
            "access_token": token,
            "token_type": "bearer",
            "user": user_data,
        }
    )
    _set_auth_cookies(response, refresh_token, csrf_token)
    return response

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if len(payload.name.strip()) < 2 or "@" not in email or len(payload.password) < 12:
        raise HTTPException(status_code=400, detail="Invalid registration details.")

    selected_std_id = None
    if payload.grade_number is not None:
        try:
            validated_grade = ProductScopePolicy.validate_supported_grade(payload.grade_number)
        except OutOfScopeGradeError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        std = db.query(Standard).filter(Standard.grade_number == validated_grade, Standard.is_active == True).first()
        if not std:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Standard {validated_grade} is not active in this environment.",
            )
        selected_std_id = std.id

    lifecycle = AuthenticationService(db)
    client_ip = resolve_client_ip(request)
    if not lifecycle.allow_auth_attempt(
        "register",
        email,
        client_ip,
        account_limit=settings.AUTH_RATE_LIMIT_REGISTER_ACCOUNT,
        ip_limit=settings.AUTH_RATE_LIMIT_REGISTER_IP,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
    ):
        raise HTTPException(status_code=429, detail="Too many authentication attempts. Please try again later.")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Unable to create account with these details.")
    user = User(name=payload.name.strip(), email=email, hashed_password=get_password_hash(payload.password), role=UserRole.STUDENT, is_active=True)
    db.add(user)
    db.flush()
    db.add(StudentProfile(user_id=user.id, standard_id=selected_std_id))
    db.commit()
    return {
        "success": True,
        "message": "Account created.",
        "requires_profile_correction": selected_std_id is None,
    }


@router.post("/profile/standard", summary="Explicitly assign or correct student standard (Std 11 or 12 only)")
def update_student_standard(
    payload: UpdateStudentStandardRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() != "STUDENT":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only student accounts may select an academic standard.")

    try:
        validated_grade = ProductScopePolicy.validate_supported_grade(payload.grade_number)
    except OutOfScopeGradeError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    std = db.query(Standard).filter(Standard.grade_number == validated_grade, Standard.is_active == True).first()
    if not std:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Standard {validated_grade} is not active in this environment.",
        )

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        profile = StudentProfile(user_id=current_user.id, standard_id=std.id)
        db.add(profile)
    else:
        profile.standard_id = std.id
    db.commit()

    scope_ctx = ProductScopePolicy.build_student_scope_context(validated_grade)
    return {
        "success": True,
        "standard_id": std.id,
        "standard_name": std.name or f"Standard {validated_grade}",
        "grade_number": validated_grade,
        **scope_ctx,
    }

@router.post("/refresh")
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    _csrf(request, db)
    raw = request.cookies.get("edunavika_refresh")
    rotated = AuthenticationService(db).rotate(raw) if raw else None
    if not rotated:
        # A losing concurrent request or invalid token must return 401 WITHOUT
        # deleting cookies. Deleting cookies on failed refresh causes a race condition
        # where a losing concurrent response clears the winning request's newly set cookies in the browser.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication session is invalid or expired.",
        )
    session, replacement_refresh, replacement_csrf = rotated
    user = db.query(User).filter(User.id == session.user_id).first()
    user_token_version = getattr(user, "token_version", 1) or 1 if user else 1
    _set_auth_cookies(response, replacement_refresh, replacement_csrf)
    return {
        "success": True,
        "access_token": create_access_token(
            subject=session.user_id,
            session_id=session.id,
            token_version=user_token_version,
        ),
        "token_type": "bearer",
    }

@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    session = _csrf(request, db)
    session.revoked_at = datetime.now(timezone.utc)
    AuthenticationService(db).revoke_family(session.family_id)
    response.delete_cookie("edunavika_refresh", path="/api/v1/auth")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"success": True}

@router.post("/logout-all")
def logout_all(response: Response, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    AuthenticationService(db).revoke_all(current_user.id)
    current_user.token_version = (getattr(current_user, "token_version", 1) or 1) + 1
    db.commit()
    response.delete_cookie("edunavika_refresh", path="/api/v1/auth")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"success": True}

@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "role": current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role),
    }

@router.get("/sessions")
def list_sessions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services.authentication_service import _ensure_utc
    sessions = db.query(AuthSession).filter(AuthSession.user_id == current_user.id, AuthSession.revoked_at.is_(None)).all()
    now_utc = datetime.now(timezone.utc)
    return [
        {
            "id": s.id,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "expires_at": s.expires_at.isoformat() if s.expires_at else None,
            "is_active": _ensure_utc(s.expires_at) > now_utc,
        }
        for s in sessions
        if _ensure_utc(s.expires_at) > now_utc
    ]

@router.delete("/sessions/{session_id}")
def revoke_session(session_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = db.query(AuthSession).filter(AuthSession.id == session_id, AuthSession.user_id == current_user.id).first()
    if not session: raise HTTPException(status_code=404, detail="Session not found.")
    session.revoked_at = datetime.now(timezone.utc)
    AuthenticationService(db).revoke_family(session.family_id)
    return {"success": True}


@router.post("/forgot-password", summary="Request Password Reset Link")
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    client_ip = resolve_client_ip(request)
    lifecycle = AuthenticationService(db)
    if not lifecycle.allow_auth_attempt(
        "password_reset",
        email,
        client_ip,
        account_limit=settings.AUTH_RATE_LIMIT_RESET_ACCOUNT,
        ip_limit=settings.AUTH_RATE_LIMIT_RESET_IP,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
    ):
        raise HTTPException(status_code=429, detail="Too many authentication attempts. Please try again later.")

    user = db.query(User).filter(User.email == email).first()

    # Generate token only if active user exists, but never leak token in response
    if user and user.is_active:
        lifecycle.issue_reset(user.id)

    # Consistent generic response prevents account enumeration (SEC-01 & SEC-02)
    return {
        "success": True,
        "message": "If an account exists associated with this email address, password reset instructions have been recorded. (Note: Email delivery service is unconfigured in offline mode; reset tokens are maintained in the secure session registry).",
    }


@router.post("/reset-password", summary="Reset Password with Token")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    success, message, user = AuthenticationService(db).reset_password_atomic(
        email=payload.email,
        raw_token=payload.token,
        new_password=payload.new_password,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )

    return {
        "success": True,
        "message": "Your password has been successfully reset! You can now log in with your new password.",
    }


@router.post("/change-password", summary="Change Password for Logged In User")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    email = payload.email.strip().lower()
    if email != current_user.email.lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You cannot change the password of another account."
        )

    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect. Please try again."
        )

    if len(payload.new_password) < 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be at least 12 characters in length."
        )

    current_user.hashed_password = get_password_hash(payload.new_password)
    current_user.token_version = (getattr(current_user, "token_version", 1) or 1) + 1
    AuthenticationService(db).revoke_all(current_user.id)
    db.commit()

    return {
        "success": True,
        "message": "Password updated successfully! Existing sessions have been revoked; please sign in again.",
    }
