import os
import sys
if sys.platform == "win32":
    try:
        import ctypes
        # SEM_FAILCRITICALERRORS (0x0001) | SEM_NOGPFAULTERRORBOX (0x0002)
        _SEM_FLAGS = 0x0001 | 0x0002
        ctypes.windll.kernel32.SetErrorMode(_SEM_FLAGS)
        _prev_thread_mode = ctypes.c_uint()
        ctypes.windll.kernel32.SetThreadErrorMode(_SEM_FLAGS, ctypes.byref(_prev_thread_mode))
    except Exception:
        pass

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.core.config import settings
from backend.app.core.database import engine, Base, SessionLocal  # noqa: F401
import backend.app.models  # noqa: F401
from backend.app.api.v1.router import api_router

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="EduNavika — Research-grade backend data foundation, GSEB curriculum hierarchy, longitudinal learning event tracking, and pedagogical intelligence contracts.",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
)

import asyncio
import contextlib
import logging

_startup_logger = logging.getLogger("edunavika.startup")


def _run_finalizer_sweep(batch_size: int = 50) -> None:
    from backend.app.services.chapter_exam_service import ChapterExamService

    with SessionLocal() as db:
        ChapterExamService.finalize_expired_sessions_batch(db, batch_size=batch_size)


@app.on_event("startup")
async def on_startup():
    if settings.ENV == "testing" or os.getenv("ENV") == "testing":
        return
    # Restart-safe unattended sweep executed off the event loop
    try:
        await asyncio.to_thread(_run_finalizer_sweep, 50)
    except Exception:
        _startup_logger.exception("Initial expired-exam finalization sweep failed; continuing startup.")

    async def _periodic_exam_finalizer():
        while True:
            await asyncio.sleep(60)
            try:
                await asyncio.to_thread(_run_finalizer_sweep, 50)
            except asyncio.CancelledError:
                raise
            except Exception:
                _startup_logger.exception("Periodic expired-exam finalization sweep failed; will retry.")

    if os.getenv("DISABLE_BACKGROUND_FINALIZER", "0") != "1":
        app.state.exam_finalizer_task = asyncio.create_task(_periodic_exam_finalizer())


@app.on_event("shutdown")
async def on_shutdown():
    task = getattr(app.state, "exam_finalizer_task", None)
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    if request.url.path.startswith("/api/v1/auth"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response

# Consistent Error Handling
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    detail_msg = exc.detail
    field_name = None
    if isinstance(detail_msg, dict):
        code = detail_msg.get("code", f"HTTP_{exc.status_code}")
        message = detail_msg.get("message", str(detail_msg))
    else:
        code = f"HTTP_{exc.status_code}"
        message = str(detail_msg)

    return JSONResponse(
        status_code=exc.status_code,
        headers=getattr(exc, "headers", None),
        content={
            "success": False,
            "error": {
                "code": code,
                "message": message,
                "field": field_name,
            }
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    first_error = errors[0] if errors else {}
    loc = first_error.get("loc", [])
    field = ".".join(str(item) for item in loc if item != "body") if loc else None
    message = first_error.get("msg", "Validation error")

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "success": False,
            "error": {
                "code": "VALIDATION_ERROR",
                "message": message,
                "field": field,
            }
        }
    )


# Health check
@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
    }


# Include API v1 routes
app.include_router(api_router, prefix=settings.API_V1_STR)

# Mount static assets for diagrams and media
from fastapi.staticfiles import StaticFiles
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

