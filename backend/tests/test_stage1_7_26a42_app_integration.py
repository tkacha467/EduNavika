from backend.app.core.config import settings
from backend.app.retrieval.runtime_provider import RetrievalResponse
from backend.app.services.grounded_copilot_adapter import handle_grounded_copilot_ask
from backend.app.services.ollama_lifecycle import CentralResourceGovernor


class _StubProvider:
    def search(self, query, mode="bm25_chunk", top_k=3, filters=None, allow_fallback=True):
        return RetrievalResponse(
            mode_requested=mode,
            mode_used=mode,
            experimental=False,
            fallback_triggered=False,
            fallback_reason=None,
            results=[
                {
                    "chunk_id": "doc_bio_p248",
                    "score": 5.1,
                    "metadata": {
                        "chunk_id": "doc_bio_p248",
                        "parent_learning_content_id": "lc-bio-1",
                        "textbook_volume": "Std 11 Biology (Combined/Single)",
                        "subject": "Biology",
                        "standard": 11,
                        "chapter_title": "Neural Control",
                        "topic_title": "Central Neural System",
                        "source_page": 248,
                        "classification_status": "VERIFIED",
                        "section_role": "BODY",
                        "content": "The central neural system includes the brain and spinal cord.",
                    },
                }
            ],
        )


def test_feature_flag_defaults_false():
    assert settings.ENABLE_GROUNDED_TUTOR_V2 is False
    assert settings.GROUNDED_TUTOR_RETRIEVAL_MODE == "bm25_chunk"


def test_grounded_adapter_returns_compatible_grounded_response():
    res = handle_grounded_copilot_ask(
        prompt="What is the central neural system?",
        requested_standard=11,
        requested_subject="Biology",
        retrieval_provider=_StubProvider(),
        governor=CentralResourceGovernor(min_free_ram_gb=1.0, ram_probe=lambda: 6.0),
        llm_runner=lambda s, u: {"message": {"content": "The CNS includes the brain and spinal cord [doc_bio_p248]."}},
    )
    assert res["answer_state"] == "GROUNDED_ANSWER"
    assert res["provider_status"] == "LOCAL_GENERATIVE_GROUNDED"
    assert len(res["sources"]) == 1
    assert res["sources"][0]["source_page"] == 248
    assert res["rejected_citations"] == []


def test_grounded_adapter_handles_resource_limited_state():
    res = handle_grounded_copilot_ask(
        prompt="What is the central neural system?",
        requested_standard=11,
        requested_subject="Biology",
        retrieval_provider=_StubProvider(),
        governor=CentralResourceGovernor(min_free_ram_gb=1.0, ram_probe=lambda: 0.4),
        llm_runner=lambda s, u: {"message": {"content": "Should not run"}},
    )
    assert res["answer_state"] == "RESOURCE_LIMITED"
    assert res["fallback_triggered"] is True
    assert res["retry_eligible"] is True
    assert res["abstention"] is True
