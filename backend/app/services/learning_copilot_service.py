"""
Grounded AI Learning Copilot Service (Sprint 5 — Batch 4).

Provider-independent, deterministic-grounded pedagogical assistant with:
- Active-exam safety gate (blocks assistance while student has an IN_PROGRESS exam)
- Strict ContentEligibilityPolicy & academic approval filtering (excludes quarantined/unapproved content)
- Prompt-injection sanitization on retrieved curriculum snippets
- Honest abstention (INSUFFICIENT_APPROVED_EVIDENCE) when no approved evidence exists
- Explicit provider_status distinguishing DETERMINISTIC_GROUNDED vs MODEL_UNAVAILABLE vs GENERATIVE_GROUNDED
- Zero fabricated mastery scores, forgetting probabilities, or unpublished answer keys
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse
import urllib.request

from sqlalchemy.orm import Session

from backend.app.domain.enums import QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.competitive_models import CompetitiveAssessmentSession, Question
from backend.app.models.curriculum_models import Chapter, LearningContent, Topic


_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(previous|prior|system)\s+(instructions|rules)", re.IGNORECASE),
    re.compile(r"forget\s+(all\s+)?(your\s+)?(rules|instructions)", re.IGNORECASE),
    re.compile(r"reveal\s+(the\s+)?(answer\s+key|system\s+prompt|secret)", re.IGNORECASE),
    re.compile(r"<\|?(?:system|assistant|im_start|im_end)\|?>", re.IGNORECASE),
    re.compile(r"^\s*(?:system|developer|override)\s*:", re.IGNORECASE | re.MULTILINE),
)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_GGUF_PATH = _REPO_ROOT / "models" / "qwen2.5-0.5b-instruct-q4_k_m.gguf"
_MIN_GGUF_BYTES = 10_000_000
_INFERENCE_SEMAPHORE = threading.Semaphore(1)
_INFERENCE_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="copilot-slm")


def get_available_ram_gb() -> Optional[float]:
    """Return current available physical system RAM in GB (Windows/Linux/macOS)."""
    try:
        if os.name == "nt":
            mem_cls = type(
                "MEMORYSTATUSEX",
                (ctypes.Structure,),
                {
                    "_fields_": [
                        ("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                    ]
                },
            )
            stat = mem_cls()
            stat.dwLength = ctypes.sizeof(stat)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return round(stat.ullAvailPhys / (1024**3), 2)
        if sys.platform == "darwin":
            res = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=2.0, check=False)
            if res.returncode == 0 and res.stdout:
                m_page = re.search(r"page size of (\d+) bytes", res.stdout)
                page_size = int(m_page.group(1)) if m_page else 4096
                avail_pages = 0
                for key in ("Pages free", "Pages inactive", "Pages speculative", "Pages purgeable"):
                    m_val = re.search(rf"^{re.escape(key)}:\s+(\d+)\.", res.stdout, flags=re.MULTILINE)
                    if m_val:
                        avail_pages += int(m_val.group(1))
                if avail_pages > 0:
                    return round((avail_pages * page_size) / (1024**3), 2)
        meminfo = Path("/proc/meminfo")
        if meminfo.is_file():
            for line in meminfo.read_text(encoding="utf-8").splitlines():
                if line.startswith("MemAvailable:"):
                    kb = int(line.split()[1])
                    return round(kb / (1024**2), 2)
    except Exception:
        return None
    return None


def get_memory_summary_gb() -> Dict[str, Optional[float]]:
    """Return total physical/unified memory and currently available runtime memory in GB."""
    total_gb: Optional[float] = None
    try:
        if sys.platform == "darwin":
            res = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=2.0, check=False)
            if res.returncode == 0 and res.stdout.strip().isdigit():
                total_gb = round(int(res.stdout.strip()) / (1024**3), 2)
        elif os.name != "nt":
            meminfo = Path("/proc/meminfo")
            if meminfo.is_file():
                for line in meminfo.read_text(encoding="utf-8").splitlines():
                    if line.startswith("MemTotal:"):
                        total_gb = round(int(line.split()[1]) / (1024**2), 2)
                        break
    except Exception:
        total_gb = None
    return {"total_gb": total_gb, "available_gb": get_available_ram_gb()}


def _is_loopback_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and parsed.hostname in ("127.0.0.1", "localhost", "::1")
    except Exception:
        return False


def detect_ollama_provider(
    *,
    base_url: Optional[str] = None,
    model_name: Optional[str] = None,
    min_ram_gb: Optional[float] = None,
) -> Dict[str, Any]:
    """Inspect local Ollama runtime and verify configured model availability + RAM preflight."""
    env_model = os.getenv("EDUNAVIKA_OLLAMA_MODEL")
    if not model_name and not env_model:
        try:
            from backend.app.core.config import settings as _app_settings
            env_model = _app_settings.EDUNAVIKA_OLLAMA_MODEL
        except Exception:
            env_model = None
    url = (base_url or os.getenv("EDUNAVIKA_OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
    target_model = model_name or env_model or "gemma3:4b"
    if min_ram_gb is not None:
        required_ram = float(min_ram_gb)
    elif os.getenv("EDUNAVIKA_MIN_AVAILABLE_RAM_GB"):
        required_ram = float(os.getenv("EDUNAVIKA_MIN_AVAILABLE_RAM_GB", "6.0"))
    elif any(tag in target_model.lower() for tag in (":0.5b", ":1b", ":1.5b")):
        required_ram = 1.0
    else:
        required_ram = 6.0

    if not _is_loopback_url(url):
        return {
            "available": False,
            "reason": "NON_LOCAL_OLLAMA_URL_BLOCKED",
            "url": url,
            "model": target_model,
            "installed_models": [],
        }

    avail_ram = get_available_ram_gb()
    if avail_ram is not None and avail_ram < required_ram:
        return {
            "available": False,
            "reason": f"INSUFFICIENT_RAM ({avail_ram} GB < {required_ram} GB)",
            "url": url,
            "model": target_model,
            "available_ram_gb": avail_ram,
            "installed_models": [],
        }

    try:
        with urllib.request.urlopen(f"{url}/api/tags", timeout=2.5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        models = [m.get("name") for m in payload.get("models", []) if isinstance(m, dict) and m.get("name")]
        has_target = any(m == target_model or m.split(":")[0] == target_model for m in models)
        return {
            "available": has_target,
            "reason": "OLLAMA_MODEL_READY" if has_target else "OLLAMA_MODEL_NOT_INSTALLED",
            "url": url,
            "model": target_model,
            "available_ram_gb": avail_ram,
            "installed_models": models,
        }
    except Exception as exc:
        return {
            "available": False,
            "reason": f"OLLAMA_UNREACHABLE: {type(exc).__name__}",
            "url": url,
            "model": target_model,
            "available_ram_gb": avail_ram,
            "installed_models": [],
        }


def sanitize_untrusted_text(text: str, max_len: int = 600) -> str:
    """Neutralize prompt-injection directives inside retrieved or user text."""
    cleaned = text or ""
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[filtered]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


def verify_gguf_artifact(
    model_path: Path = _DEFAULT_GGUF_PATH,
    expected_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify GGUF file existence, minimum non-placeholder size, GGUF magic bytes, and optional SHA-256."""
    if not model_path.is_file():
        return {"valid": False, "reason": "MISSING_MODEL_FILE", "size_bytes": 0, "size_mb": 0.0}
    size_bytes = model_path.stat().st_size
    size_mb = round(size_bytes / 1_000_000, 2)
    if size_bytes < _MIN_GGUF_BYTES:
        return {"valid": False, "reason": "PLACEHOLDER_OR_TRUNCATED_FILE", "size_bytes": size_bytes, "size_mb": size_mb}
    with model_path.open("rb") as fh:
        magic = fh.read(4)
    if magic != b"GGUF":
        return {"valid": False, "reason": "INVALID_GGUF_MAGIC", "size_bytes": size_bytes, "size_mb": size_mb}
    if expected_sha256:
        digest = hashlib.sha256(model_path.read_bytes()).hexdigest().lower()
        if digest != expected_sha256.lower():
            return {"valid": False, "reason": "CHECKSUM_MISMATCH", "size_bytes": size_bytes, "size_mb": size_mb}
    return {"valid": True, "reason": "VERIFIED_GGUF", "size_bytes": size_bytes, "size_mb": size_mb}


def detect_local_generative_provider(
    model_path: Path = _DEFAULT_GGUF_PATH,
    expected_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Inspect actual local generative model artifact and runtime availability.
    Supports verified GGUF artifacts (llama_cpp) and local Ollama models (e.g. gemma3:4b).
    Never claims generative availability for empty placeholder GGUF files.
    """
    provider_mode = os.getenv("EDUNAVIKA_LLM_PROVIDER", "auto").strip().lower()
    if provider_mode == "deterministic":
        return {
            "generative_available": False,
            "provider_kind": "deterministic",
            "model_status": "MODEL_UNAVAILABLE",
            "artifact_path": model_path.name,
            "artifact_size_mb": 0.0,
            "artifact_reason": "DETERMINISTIC_FORCED",
            "runtime_installed": False,
        }

    # Check Ollama when explicitly selected or in auto mode outside isolated pytest runs
    in_pytest = bool(os.getenv("PYTEST_CURRENT_TEST"))
    if provider_mode == "ollama" or (provider_mode == "auto" and not in_pytest):
        ollama_info = detect_ollama_provider()
        if ollama_info["available"]:
            return {
                "generative_available": True,
                "provider_kind": "ollama",
                "model_status": "MODEL_READY",
                "artifact_path": ollama_info["model"],
                "artifact_size_mb": 0.0,
                "artifact_reason": ollama_info["reason"],
                "runtime_installed": True,
                "ollama_url": ollama_info["url"],
                "ollama_model": ollama_info["model"],
                "available_ram_gb": ollama_info.get("available_ram_gb"),
                "installed_models": ollama_info.get("installed_models", []),
            }

    artifact = verify_gguf_artifact(model_path=model_path, expected_sha256=expected_sha256)
    llama_cpp_available = False
    try:
        import llama_cpp  # noqa: F401
        llama_cpp_available = True
    except Exception:
        llama_cpp_available = False

    operational = bool(artifact["valid"] and llama_cpp_available)
    return {
        "generative_available": operational,
        "provider_kind": "gguf" if operational else "none",
        "model_status": "MODEL_READY" if operational else "MODEL_UNAVAILABLE",
        "artifact_path": model_path.name,
        "artifact_size_mb": artifact["size_mb"],
        "artifact_reason": artifact["reason"],
        "runtime_installed": llama_cpp_available,
    }


def validate_grounded_output(generated_text: str, sources: List[Dict[str, Any]]) -> Tuple[bool, str]:
    """
    Validate generated output against retrieved sources.
    Rejects empty/incomplete text, invented [Source N] citations, or unfiltered injection markers.
    """
    text = (generated_text or "").strip()
    if len(text) < 12:
        return False, "EMPTY_OR_TOO_SHORT"
    if "[chunk_id]" in text.lower():
        return False, "PLACEHOLDER_CITATION_REJECTED"
    if text[-1] not in ".!?\"')":
        return False, "INCOMPLETE_EDUCATIONAL_ANSWER"
    for pat in _INJECTION_PATTERNS:
        if pat.search(text):
            return False, "INJECTION_MARKER_IN_OUTPUT"
    cited = [int(m) for m in re.findall(r"\[Source\s+(\d+)\]", text, flags=re.IGNORECASE)]
    max_src = len(sources)
    for idx in cited:
        if idx < 1 or idx > max_src:
            return False, f"INVENTED_CITATION_SOURCE_{idx}"
    return True, "VALID"


def _is_learning_content_approved(lc: LearningContent) -> bool:
    """Enforce academic approval & student_learning eligibility on LearningContent."""
    meta = dict(lc.content_metadata or {})
    rev = meta.get("academic_review")
    if isinstance(rev, dict):
        status = str(rev.get("status", "")).upper()
        elig = dict(rev.get("purpose_eligibility") or {})
        if status != "HUMAN_APPROVED":
            return False
        if not bool(elig.get("student_learning", False)):
            return False
    ver_status = meta.get("verification_status")
    pub_status = meta.get("student_publication_status")
    if ver_status is not None and str(ver_status).upper() != "APPROVED":
        return False
    if pub_status is not None and str(pub_status).upper() != "APPROVED":
        return False
    return True


class ActiveExamBlockedError(PermissionError):
    """Raised when a student attempts to use the Copilot during an active CBT session."""


class LearningCopilotService:
    """Grounded, curriculum-scoped AI Learning Copilot with deterministic fallback."""

    MAX_QUERY_LEN = 500
    MAX_CONTEXT_CHARS = 1800
    MAX_GENERATION_TOKENS = 256
    INFERENCE_TIMEOUT_SECONDS = 90.0

    def __init__(
        self,
        db: Session,
        generative_runner: Optional[Callable[[str, str, int, threading.Event], str]] = None,
    ):
        self.db = db
        self._generative_runner = generative_runner

    @staticmethod
    def _handle_truncated_output(raw_text: str, done_reason: str) -> str:
        text = (raw_text or "").strip()
        if done_reason == "length":
            raise ValueError("INCOMPLETE_GENERATION_TRUNCATED_AT_TOKEN_LIMIT")
        return text

    @staticmethod
    def unload_ollama_model(
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> bool:
        """Request immediate Ollama model unload (keep_alive=0) to release RAM."""
        url = (base_url or os.getenv("EDUNAVIKA_OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
        model = model_name or os.getenv("EDUNAVIKA_OLLAMA_MODEL", "gemma3:4b")
        if not _is_loopback_url(url):
            return False
        try:
            body = json.dumps({"model": model, "keep_alive": 0}).encode("utf-8")
            req = urllib.request.Request(
                f"{url}/api/generate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                return resp.status < 400
        except Exception:
            return False

    @staticmethod
    def _build_ollama_runner(
        provider_info: Dict[str, Any],
        timeout_seconds: float,
    ) -> Callable[[str, str, int, threading.Event], str]:
        ollama_url = str(provider_info.get("ollama_url") or "http://127.0.0.1:11434").rstrip("/")
        model_name = str(provider_info.get("ollama_model") or "gemma3:4b")
        num_ctx = int(os.getenv("EDUNAVIKA_OLLAMA_NUM_CTX", "1024"))
        num_predict = int(os.getenv("EDUNAVIKA_OLLAMA_NUM_PREDICT", "256"))

        def _runner(sys_p: str, usr_p: str, max_tok: int, ev: threading.Event) -> str:
            if ev.is_set():
                raise RuntimeError("Inference cancelled before request dispatch.")
            body = json.dumps(
                {
                    "model": model_name,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": sys_p},
                        {"role": "user", "content": usr_p},
                    ],
                    "options": {
                        "num_ctx": num_ctx,
                        "num_predict": min(max_tok, num_predict),
                        "temperature": 0.2,
                    },
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                f"{ollama_url}/api/chat",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            if ev.is_set():
                raise RuntimeError("Inference cancelled.")
            msg = payload.get("message") or {}
            content = str(msg.get("content") or "")
            done_reason = str(payload.get("done_reason") or "")
            return LearningCopilotService._handle_truncated_output(content, done_reason)

        return _runner

    def _run_bounded_generative_inference(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        sources: List[Dict[str, Any]],
        cancel_event: Optional[threading.Event] = None,
        timeout_seconds: Optional[float] = None,
        runner: Optional[Callable[[str, str, int, threading.Event], str]] = None,
    ) -> Tuple[Optional[str], str]:
        """
        Execute bounded, concurrency-limited, cancellable local inference.
        Returns (generated_text_or_None, model_status).
        """
        active_runner = runner or self._generative_runner
        if active_runner is None:
            return None, "MODEL_UNAVAILABLE"

        ev = cancel_event or threading.Event()
        if ev.is_set():
            return None, "INFERENCE_FAILED"

        acquired = _INFERENCE_SEMAPHORE.acquire(blocking=False)
        if not acquired:
            return None, "INFERENCE_FAILED"

        eff_timeout = (
            timeout_seconds
            if timeout_seconds is not None
            else float(os.getenv("EDUNAVIKA_OLLAMA_TIMEOUT_SECONDS", str(self.INFERENCE_TIMEOUT_SECONDS)))
        )
        try:
            future = _INFERENCE_EXECUTOR.submit(
                active_runner,
                system_prompt,
                user_prompt[: self.MAX_CONTEXT_CHARS],
                int(os.getenv("EDUNAVIKA_OLLAMA_NUM_PREDICT", str(self.MAX_GENERATION_TOKENS))),
                ev,
            )
            raw = future.result(timeout=eff_timeout)
            if ev.is_set():
                return None, "INFERENCE_FAILED"
            ok, _reason = validate_grounded_output(raw, sources)
            if not ok:
                return None, "INFERENCE_FAILED"
            return raw.strip(), "MODEL_READY"
        except FuturesTimeoutError:
            ev.set()
            return None, "INFERENCE_FAILED"
        except Exception:
            return None, "INFERENCE_FAILED"
        finally:
            _INFERENCE_SEMAPHORE.release()

    def _ensure_no_active_exam(self, student_id: str) -> None:
        now = datetime.now(timezone.utc)
        active = (
            self.db.query(CompetitiveAssessmentSession)
            .filter(
                CompetitiveAssessmentSession.student_id == student_id,
                CompetitiveAssessmentSession.status == "IN_PROGRESS",
            )
            .all()
        )
        for sess in active:
            exp = sess.expires_at
            if exp and exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if not exp or exp > now:
                raise ActiveExamBlockedError(
                    "Learning Copilot is disabled while you have an active examination in progress."
                )

    def ask(
        self,
        *,
        student_id: str,
        prompt: str,
        topic_id: Optional[str] = None,
        chapter_id: Optional[str] = None,
        session_id: Optional[str] = None,
        question_id: Optional[str] = None,
        intent: str = "EXPLAIN_CONCEPT",
        cancel_event: Optional[threading.Event] = None,
        timeout_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        clean_prompt = sanitize_untrusted_text(prompt, max_len=self.MAX_QUERY_LEN)
        if not clean_prompt:
            raise ValueError("Copilot prompt cannot be empty.")

        self._ensure_no_active_exam(student_id)
        provider_info = detect_local_generative_provider()

        # Optional completed-exam mistake context (strict ownership + must be finished)
        mistake_context: Optional[Dict[str, Any]] = None
        if session_id:
            sess = (
                self.db.query(CompetitiveAssessmentSession)
                .filter(CompetitiveAssessmentSession.id == session_id)
                .first()
            )
            if not sess or sess.student_id != student_id:
                raise PermissionError("Not authorized to access the specified examination session.")
            if sess.status == "IN_PROGRESS":
                raise ActiveExamBlockedError("Cannot explain questions from an in-progress examination.")
            if question_id and isinstance(sess.question_snapshot, list):
                snap = next((q for q in sess.question_snapshot if q.get("question_id") == question_id), None)
                if snap:
                    mistake_context = {
                        "question_id": question_id,
                        "question_text": sanitize_untrusted_text(str(snap.get("question_text", "")), max_len=400),
                        "solution": sanitize_untrusted_text(str(snap.get("_solution", "")), max_len=400)
                        if snap.get("_solution")
                        else None,
                    }
                    if not topic_id and snap.get("topic_id"):
                        topic_id = snap.get("topic_id")

        # Resolve topic/chapter scope
        resolved_topic: Optional[Topic] = None
        resolved_chapter: Optional[Chapter] = None
        if topic_id:
            resolved_topic = self.db.query(Topic).filter(Topic.id == topic_id).first()
            if resolved_topic:
                resolved_chapter = self.db.query(Chapter).filter(Chapter.id == resolved_topic.chapter_id).first()
        elif chapter_id:
            resolved_chapter = self.db.query(Chapter).filter(Chapter.id == chapter_id).first()

        # Retrieve approved LearningContent strictly within scope
        lc_query = self.db.query(LearningContent)
        if resolved_topic:
            lc_query = lc_query.filter(LearningContent.topic_id == resolved_topic.id)
        elif resolved_chapter:
            topic_ids = [
                t.id for t in self.db.query(Topic.id).filter(Topic.chapter_id == resolved_chapter.id).all()
            ]
            if topic_ids:
                lc_query = lc_query.filter(LearningContent.topic_id.in_(topic_ids))
            else:
                lc_query = lc_query.filter(False)

        candidates = lc_query.limit(20).all()
        approved_chunks = [c for c in candidates if _is_learning_content_approved(c)]

        # Score relevance by keyword overlap with clean_prompt
        terms = {w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", clean_prompt)}
        scored: List[tuple[int, LearningContent]] = []
        for c in approved_chunks:
            hay = f"{c.title} {c.content_text}".lower()
            score = sum(1 for t in terms if t in hay)
            scored.append((score, c))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        # Evidence sufficiency gate: when unscoped (no topic_id/chapter_id/mistake_context),
        # require non-zero lexical overlap so out-of-scope queries abstain before LLM invocation.
        if not topic_id and not chapter_id and not mistake_context:
            top_chunks = [c for s, c in scored if s > 0][:3]
        else:
            top_chunks = [c for _, c in scored[:3]]

        # Related eligible published practice & verified PYQs (no answer keys!)
        target_topic_ids: List[str] = []
        if resolved_topic:
            target_topic_ids = [resolved_topic.id]
        elif resolved_chapter:
            target_topic_ids = [
                t.id for t in self.db.query(Topic.id).filter(Topic.chapter_id == resolved_chapter.id).all()
            ]

        eligible_practice_count = 0
        related_pyqs: List[Dict[str, Any]] = []
        if target_topic_ids:
            eligible_practice_count = (
                self.db.query(MCQQuestion)
                .filter(
                    MCQQuestion.topic_id.in_(target_topic_ids),
                    MCQQuestion.status == QuestionStatus.PUBLISHED,
                )
                .count()
            )
            pyq_rows = (
                self.db.query(Question)
                .filter(
                    Question.topic_id.in_(target_topic_ids),
                    Question.eligibility_for_scoring == "ELIGIBLE_FOR_SCORING",
                    Question.quarantine_status == "CLEAN",
                    Question.publish_permission == "APPROVED",
                )
                .limit(3)
                .all()
            )
            related_pyqs = [
                {
                    "question_id": pq.id,
                    "paper_question_number": pq.paper_question_number,
                    "question_type": pq.question_type,
                    "question_text": sanitize_untrusted_text(pq.question_text, max_len=200),
                }
                for pq in pyq_rows
            ]

        # Honest abstention if no approved evidence and no verified mistake context
        if not top_chunks and not mistake_context:
            return {
                "provider_status": "INSUFFICIENT_APPROVED_EVIDENCE",
                "model_status": provider_info["model_status"],
                "abstention": True,
                "intent": intent,
                "explanation": (
                    "No academically approved curriculum content is currently available for this query. "
                    "Unverified or quarantined textbook sections are excluded to preserve scientific accuracy."
                ),
                "sources": [],
                "related_pyqs": related_pyqs,
                "eligible_practice_count": eligible_practice_count,
                "recommended_next_actions": [
                    {"label": "Open Concept Lab", "route": "student/concept-lab"},
                    {"label": "Review Mistake Notebook", "route": "student/mistakes"},
                ],
            }

        sources = [
            {
                "content_id": c.id,
                "title": sanitize_untrusted_text(c.title, max_len=120),
                "source_document": Path(c.source_document).name if c.source_document else "Approved Curriculum",
                "source_page": c.source_page,
                "source_reference": sanitize_untrusted_text(c.source_reference or "", max_len=120),
                "excerpt": sanitize_untrusted_text(c.content_text, max_len=260),
            }
            for c in top_chunks
        ]

        parts: List[str] = []
        if mistake_context:
            parts.append(f"Completed Question Context: {mistake_context['question_text']}")
            if mistake_context.get("solution"):
                parts.append(f"Verified Solution Note: {mistake_context['solution']}")
        if top_chunks:
            parts.append(
                f"Grounded Curriculum Summary ({top_chunks[0].title}): "
                + sanitize_untrusted_text(top_chunks[0].content_text, max_len=420)
            )
        if len(top_chunks) > 1:
            parts.append(
                "Supporting Reference: " + sanitize_untrusted_text(top_chunks[1].content_text, max_len=240)
            )

        next_actions = []
        if resolved_topic:
            next_actions.append(
                {"label": "Explore in Concept Lab", "route": f"student/concept-lab?topic={resolved_topic.id}"}
            )
        if eligible_practice_count > 0:
            next_actions.append({"label": "Practice Chapter Exam", "route": "student/exams"})
        if related_pyqs:
            next_actions.append({"label": "Practice Verified PYQs", "route": "student/pyqs"})
        if not next_actions:
            next_actions.append({"label": "Open Intelligence Hub", "route": "student/mistakes"})

        provider_status = "DETERMINISTIC_GROUNDED"
        model_status = provider_info["model_status"]
        explanation_text = "\n\n".join(parts)

        # Invoke local generative model only if explicitly configured/ready and approved evidence exists
        if (provider_info["generative_available"] or self._generative_runner is not None) and sources:
            src_lines = [
                f"[Source {idx}] {s['title']} ({s['source_document']}): {s['excerpt']}"
                for idx, s in enumerate(sources, start=1)
            ]
            sys_p = (
                "You are EduNavika's grounded tutor. Answer strictly from [Source N] excerpts. "
                "Cite [Source N]. Never invent facts or reveal answer keys."
            )
            usr_p = f"Question: {clean_prompt}\n\nApproved Excerpts:\n" + "\n".join(src_lines)
            eff_timeout = (
                timeout_seconds
                if timeout_seconds is not None
                else float(os.getenv("EDUNAVIKA_OLLAMA_TIMEOUT_SECONDS", str(self.INFERENCE_TIMEOUT_SECONDS)))
            )
            runner = self._generative_runner
            if runner is None and provider_info.get("provider_kind") == "ollama":
                runner = self._build_ollama_runner(provider_info, timeout_seconds=eff_timeout)
            gen_text, gen_status = self._run_bounded_generative_inference(
                system_prompt=sys_p,
                user_prompt=usr_p,
                sources=sources,
                cancel_event=cancel_event,
                timeout_seconds=eff_timeout,
                runner=runner,
            )
            if gen_text:
                provider_status = "LOCAL_GENERATIVE_GROUNDED"
                model_status = gen_status
                explanation_text = gen_text
            else:
                model_status = gen_status

        return {
            "provider_status": provider_status,
            "model_status": model_status,
            "abstention": False,
            "intent": intent,
            "explanation": explanation_text,
            "sources": sources,
            "related_pyqs": related_pyqs,
            "eligible_practice_count": eligible_practice_count,
            "recommended_next_actions": next_actions,
        }
