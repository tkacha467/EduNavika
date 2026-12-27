from fastapi import APIRouter
from backend.app.api.v1.endpoints import (
    curriculum,
    content,
    mcqs,
    assessments,
    attempts,
    learning_events,
    performance,
    revision,
    forgetting_signals,
    teacher_actions,
    users,
    adaptive,
    auth,
    retrieval,
    competitive,
    exams,
    longitudinal,
    academic_review,
    institutional,
    teacher,
    students,
    research_adaptive,
)
from backend.app.core.config import settings

api_router = APIRouter()

# Competitive Examination & Assessment Engine
api_router.include_router(competitive.router)

# Student Chapter & Combined-Chapter Examination Engine (Sprint 1)
api_router.include_router(exams.router)

# Longitudinal Five-Round Assessment Engine (Phase E.3)
api_router.include_router(longitudinal.router)

# Curriculum Retrieval
api_router.include_router(retrieval.router, tags=["Curriculum Retrieval"])

# Authentication & Password Recovery
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])

# Adaptive Learning & Knowledge Decay
api_router.include_router(adaptive.router, tags=["Adaptive Learning"])

# Curriculum hierarchy
api_router.include_router(curriculum.router, tags=["Curriculum"])

# Learning Content
api_router.include_router(content.router, tags=["Learning Content"])

# MCQs & Question Provenance
api_router.include_router(mcqs.router, tags=["MCQs"])

# Assessments
api_router.include_router(assessments.router, tags=["Assessments"])

# Student Attempts & Answers
api_router.include_router(attempts.router, tags=["Student Attempts"])

# Research-Grade Longitudinal Learning Events
api_router.include_router(learning_events.router, tags=["Learning Events"])

# Topic Performance Evidence Aggregation
api_router.include_router(performance.router, tags=["Topic Performance"])

# Revision Plans
api_router.include_router(revision.router, tags=["Revision"])

# Forgetting Evidence Signals
api_router.include_router(forgetting_signals.router, tags=["Forgetting Signals"])

# Teacher Interventions / Actions
api_router.include_router(teacher_actions.router, tags=["Teacher Actions"])

# Academic Content Review (Sprint 2)
api_router.include_router(academic_review.router)

# Institutional & Cohort Management (Sprint 7B)
api_router.include_router(institutional.router)

# Teacher Intelligence & Interventions (Sprint 7C / 7E)
api_router.include_router(teacher.router)
api_router.include_router(teacher.student_router)

# Student Learning Profile (EI-5B)
api_router.include_router(students.router)

# Users & Profiles
api_router.include_router(users.router, tags=["Users & Profiles"])

# Gated Research-Only Adaptive Intelligence (disabled by default)
if settings.ENABLE_RESEARCH_ADAPTIVE_API:
    api_router.include_router(research_adaptive.router)
