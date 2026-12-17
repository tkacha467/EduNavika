from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.core.security import (
    get_current_teacher,
    verify_teacher_cohort_access,
    verify_teacher_ownership,
)
from backend.app.models import TeacherProfile, StudentProfile, Topic, TeacherAction, User
from backend.app.schemas.teacher_action import TeacherActionCreate, TeacherActionResponse

router = APIRouter()


@router.post("/teacher-actions", response_model=TeacherActionResponse, status_code=status.HTTP_201_CREATED, summary="Log a teacher intervention/action")
def create_teacher_action(
    payload: TeacherActionCreate,
    current_user: User = Depends(get_current_teacher),
    db: Session = Depends(get_db)
):
    teacher = db.query(TeacherProfile).filter(TeacherProfile.id == payload.teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher profile not found")
    verify_teacher_ownership(current_user, teacher, "log teacher interventions on behalf of another teacher")

    student = db.query(StudentProfile).filter(StudentProfile.id == payload.student_id).first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")

    topic = db.query(Topic).filter(Topic.id == payload.topic_id).first()
    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    verify_teacher_cohort_access(
        current_user,
        db,
        student_id=payload.student_id,
        topic_id=payload.topic_id,
    )

    action = TeacherAction(**payload.model_dump())
    db.add(action)
    db.commit()
    db.refresh(action)
    return action


@router.get("/teachers/{id}/actions", response_model=List[TeacherActionResponse], summary="List interventions logged by teacher")
def get_teacher_actions(
    id: str,
    current_user: User = Depends(get_current_teacher),
    db: Session = Depends(get_db)
):
    teacher = db.query(TeacherProfile).filter(TeacherProfile.id == id).first()
    if not teacher:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Teacher profile not found")
    verify_teacher_ownership(current_user, teacher, "view another teacher's intervention records")

    rows = db.query(TeacherAction).filter(TeacherAction.teacher_id == id).order_by(TeacherAction.created_at.desc()).all()
    role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    if role_val.upper() == "ADMIN":
        return rows

    scoped: List[TeacherAction] = []
    for act in rows:
        try:
            verify_teacher_cohort_access(
                current_user,
                db,
                student_id=act.student_id,
                topic_id=act.topic_id,
            )
            scoped.append(act)
        except HTTPException:
            continue
    return scoped
