import os
from typing import Any, Dict, Optional
from backend.app.core.config import settings
from backend.app.retrieval.runtime_provider import RuntimeRetrievalProvider
from backend.app.services.grounded_tutor_service import (
    TutorAnswerState,
    answer_grounded_question,
    make_ollama_runner,
)
from backend.app.services.ollama_lifecycle import CentralResourceGovernor, OllamaLifecycleManager

_DEFAULT_CORPUS_FP = "4B9B49420611256E3BD518DA253492D7D8F029F02E0A2E651CE14FEA30FE3F66"
_STATE_TO_PROVIDER = {
    TutorAnswerState.GROUNDED_ANSWER: "LOCAL_GENERATIVE_GROUNDED",
    TutorAnswerState.INSUFFICIENT_EVIDENCE: "INSUFFICIENT_APPROVED_EVIDENCE",
    TutorAnswerState.OUT_OF_CURRICULUM: "INSUFFICIENT_APPROVED_EVIDENCE",
    TutorAnswerState.MODEL_UNAVAILABLE: "MODEL_UNAVAILABLE",
    TutorAnswerState.GENERATION_TIMEOUT: "MODEL_UNAVAILABLE",
    TutorAnswerState.INVALID_GENERATION: "DETERMINISTIC_GROUNDED",
    TutorAnswerState.SAFE_FALLBACK: "DETERMINISTIC_GROUNDED",
}
_STATE_TO_MODEL_STATUS = {
    TutorAnswerState.GROUNDED_ANSWER: "MODEL_READY",
    TutorAnswerState.INSUFFICIENT_EVIDENCE: "MODEL_READY",
    TutorAnswerState.OUT_OF_CURRICULUM: "MODEL_READY",
    TutorAnswerState.MODEL_UNAVAILABLE: "MODEL_UNAVAILABLE",
    TutorAnswerState.GENERATION_TIMEOUT: "INFERENCE_FAILED",
    TutorAnswerState.INVALID_GENERATION: "INFERENCE_FAILED",
    TutorAnswerState.SAFE_FALLBACK: "MODEL_READY",
}

_provider_instance: Optional[RuntimeRetrievalProvider] = None
_governor_instance = CentralResourceGovernor(min_free_ram_gb=1.0, max_queue=2)
_lifecycle_instance = OllamaLifecycleManager(default_keep_alive="120s")


def get_runtime_retrieval_provider() -> RuntimeRetrievalProvider:
    global _provider_instance
    if _provider_instance is None:
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
        db_path = os.getenv("EDUNAVIKA_ACADEMIC_DB_PATH", os.path.join(base, "data", "local", "edunavika_academic_work.db"))
        model_dir = os.path.join(base, "data", "local", "models", "all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41")
        _provider_instance = RuntimeRetrievalProvider(
            db_path=db_path,
            model_dir=model_dir,
            fp32_bundle_dir=os.path.join(base, "data", "local", "indices", "stage1726a3_fp32_224"),
            int8_bundle_dir=os.path.join(base, "data", "local", "indices", "stage1726a3_int8_224"),
            corpus_fingerprint=os.getenv("EDUNAVIKA_CORPUS_FP", _DEFAULT_CORPUS_FP),
        )
    return _provider_instance


def handle_grounded_copilot_ask(
    *,
    prompt: str,
    intent: str = "EXPLAIN_CONCEPT",
    requested_standard: Optional[int] = None,
    requested_subject: Optional[str] = None,
    retrieval_provider: Optional[RuntimeRetrievalProvider] = None,
    governor: Optional[CentralResourceGovernor] = None,
    lifecycle: Optional[OllamaLifecycleManager] = None,
    llm_runner=None,
) -> Dict[str, Any]:
    provider = retrieval_provider or get_runtime_retrieval_provider()
    gov = governor or _governor_instance
    mgr = lifecycle or _lifecycle_instance
    mode = settings.GROUNDED_TUTOR_RETRIEVAL_MODE or "bm25_chunk"

    if settings.ENABLE_NEURO_SYMBOLIC_MATH:
        from backend.app.services.neuro_symbolic_math import MathRequest, MathRoute, route_natural_question, solve_math_request
        route = route_natural_question(prompt)
        if route == MathRoute.EXACT_ARITHMETIC:
            mres = solve_math_request(MathRequest(operation=route, expression=prompt.strip()))
            return {
                "provider_status": "DETERMINISTIC_GROUNDED",
                "model_status": "MODEL_READY",
                "abstention": False,
                "intent": intent,
                "explanation": f"Verified result: {mres.exact_result}",
                "sources": [],
                "related_pyqs": [],
                "eligible_practice_count": 0,
                "recommended_next_actions": [],
                "answer_state": "GROUNDED_ANSWER" if mres.verification_state.value == "SYMBOLICALLY_VERIFIED" else "SAFE_FALLBACK",
                "question_route": mres.route.value,
                "exact_math_result": mres.exact_result,
                "math_verification_state": mres.verification_state.value,
                "math_steps": mres.steps,
                "math_units": mres.units,
                "math_assumptions": mres.assumptions,
                "formula_verification_status": mres.formula_verification_status,
                "llm_used": False,
                "fallback_triggered": False,
                "fallback_reason": None,
                "retry_eligible": False,
                "rejected_citations": [],
                "model_id": None,
            }

    filters: Dict[str, Any] = {}
    if requested_standard is not None:
        filters["standard"] = requested_standard
    if requested_subject is not None:
        filters["subject"] = requested_subject

    ret_resp = provider.search(prompt, mode=mode, top_k=3, filters=filters or None)

    with gov.acquire_generation_slot() as slot:
        if not slot["admitted"]:
            ev_resp = answer_grounded_question(
                prompt,
                ret_resp,
                requested_standard=requested_standard,
                requested_subject=requested_subject,
                llm_runner=None,
                model_id=settings.EDUNAVIKA_OLLAMA_MODEL,
            )
            return {
                "provider_status": "MODEL_UNAVAILABLE",
                "model_status": "MODEL_UNAVAILABLE",
                "abstention": True,
                "intent": intent,
                "explanation": "Local AI generation is temporarily paused due to limited system memory or queue capacity. Showing verified textbook sources.",
                "sources": [
                    {
                        "content_id": c["chunk_id"],
                        "title": c.get("topic_title") or c.get("chapter_title") or "Textbook Reference",
                        "source_document": c.get("textbook_volume") or "",
                        "source_page": c.get("source_page"),
                        "source_reference": f"{c.get('textbook_volume', '')} p.{c.get('source_page')}",
                        "excerpt": "",
                    }
                    for c in ev_resp.citations
                ],
                "related_pyqs": [],
                "eligible_practice_count": 0,
                "recommended_next_actions": [],
                "answer_state": "RESOURCE_LIMITED",
                "retrieval_mode_requested": ret_resp.mode_requested,
                "retrieval_mode_used": ret_resp.mode_used,
                "fallback_triggered": True,
                "fallback_reason": slot["reason"],
                "abstention_reason": "RESOURCE_LIMITED",
                "retry_eligible": True,
                "rejected_citations": [],
                "model_id": settings.EDUNAVIKA_OLLAMA_MODEL,
            }

        runner = llm_runner
        if runner is None:
            st = mgr.status(settings.EDUNAVIKA_OLLAMA_MODEL)
            if st["reachable"] and st["model_installed"]:
                runner = make_ollama_runner(
                    base_url=settings.EDUNAVIKA_OLLAMA_URL,
                    model_name=settings.EDUNAVIKA_OLLAMA_MODEL,
                    num_ctx=2048,
                    num_predict=256,
                    temperature=0.2,
                    top_p=0.9,
                    timeout_s=float(settings.EDUNAVIKA_OLLAMA_TIMEOUT_SECONDS),
                )

        res = answer_grounded_question(
            prompt,
            ret_resp,
            requested_standard=requested_standard,
            requested_subject=requested_subject,
            llm_runner=runner,
            model_id=settings.EDUNAVIKA_OLLAMA_MODEL,
        )

    sources = [
        {
            "content_id": c["chunk_id"],
            "title": c.get("topic_title") or c.get("chapter_title") or "Textbook Reference",
            "source_document": c.get("textbook_volume") or "",
            "source_page": c.get("source_page"),
            "source_reference": f"{c.get('textbook_volume', '')} p.{c.get('source_page')}",
            "excerpt": "",
        }
        for c in res.citations
    ]
    return {
        "provider_status": _STATE_TO_PROVIDER[res.answer_state],
        "model_status": _STATE_TO_MODEL_STATUS[res.answer_state],
        "abstention": res.answer_state in {TutorAnswerState.INSUFFICIENT_EVIDENCE, TutorAnswerState.OUT_OF_CURRICULUM, TutorAnswerState.MODEL_UNAVAILABLE},
        "intent": intent,
        "explanation": res.answer_text,
        "sources": sources,
        "related_pyqs": [],
        "eligible_practice_count": 0,
        "recommended_next_actions": [],
        "answer_state": res.answer_state.value,
        "retrieval_mode_requested": res.retrieval_mode_requested,
        "retrieval_mode_used": res.retrieval_mode_used,
        "fallback_triggered": res.fallback_triggered,
        "fallback_reason": res.fallback_reason,
        "abstention_reason": res.abstention_reason,
        "retry_eligible": res.answer_state in {TutorAnswerState.MODEL_UNAVAILABLE, TutorAnswerState.GENERATION_TIMEOUT, TutorAnswerState.INVALID_GENERATION},
        "rejected_citations": res.rejected_citations,
        "model_id": res.model_id,
    }
