from backend.app.retrieval.rag_guard import CitationIntegrityValidator, RAGEvidenceGate


def test_rag_gate_blocks_out_of_scope_rrf_hits_before_llm():
    gate = RAGEvidenceGate()
    # Reproduces NL-STABILIZE failure: out-of-scope query received low-relevance RRF hits
    rrf_hits = [
        {
            "chunk_id": "p8",
            "score": 0.016,
            "retrieval_method": "hybrid",
            "metadata": {
                "chunk_id": "p8",
                "standard": 12,
                "subject": "Biology",
                "content": "DNA replication is semiconservative and catalyzed by DNA polymerase.",
            },
        }
    ]
    decision = gate.evaluate("What is the capital of France?", rrf_hits, requested_standard=12)
    assert decision.sufficient is False
    assert decision.abstention_message == "INSUFFICIENT_CONTEXT"
    assert decision.supplied_chunk_ids == []


def test_rag_gate_blocks_retired_standard_and_quarantined_content():
    gate = RAGEvidenceGate()
    hits = [
        {
            "chunk_id": "c_std10",
            "score": 5.0,
            "retrieval_method": "lexical",
            "metadata": {"chunk_id": "c_std10", "standard": 10, "subject": "Science", "content": "Chemical equations"},
        },
        {
            "chunk_id": "c_quar",
            "score": 5.0,
            "retrieval_method": "lexical",
            "metadata": {
                "chunk_id": "c_quar",
                "standard": 11,
                "subject": "Physics",
                "quarantine_status": "QUARANTINED",
                "content": "Gauss law electric flux",
            },
        },
    ]
    assert gate.evaluate("Chemical equations", hits, requested_standard=10).sufficient is False
    assert gate.evaluate("Gauss law electric flux", hits, requested_standard=11, requested_subject="Physics").sufficient is False


def test_citation_validator_rejects_placeholder_and_fabricated_citations():
    # Reproduces literal [chunk_id] placeholder output
    bad1 = CitationIntegrityValidator.validate("[chunk_id]p8[/chunk_id]", supplied_chunk_ids=["p8"])
    assert bad1.valid is False
    assert "chunk_id" in bad1.rejected_citations
    assert bad1.safe_response == "INSUFFICIENT_CONTEXT"

    bad2 = CitationIntegrityValidator.validate("Gauss law holds [fake_999].", supplied_chunk_ids=["p6"])
    assert bad2.valid is False
    assert bad2.rejected_citations == ["fake_999"]
    assert bad2.safe_response == "INSUFFICIENT_CONTEXT"

    ok = CitationIntegrityValidator.validate("Gauss law relates flux to enclosed charge [p6].", supplied_chunk_ids=["p6"])
    assert ok.valid is True
    assert ok.cited_ids == ["p6"]
