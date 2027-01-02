import os
import tempfile
import numpy as np
import pytest
from tokenizers import Tokenizer
from backend.app.retrieval.token_chunking import (
    TokenChunkConfig,
    aggregate_chunks_to_parents,
    chunk_record_tokens,
)
from backend.app.retrieval.embeddings.onnx_minilm import OnnxMiniLMEmbeddingModel
from backend.app.retrieval.vector_store.faiss_store import FAISSStore
from backend.app.retrieval.index_manifest import (
    load_faiss_bundle_verified,
    save_faiss_bundle_atomic,
)

MODEL_DIR = r"D:\EduNavika_INT01\data\local\models\all-MiniLM-L6-v2\1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
HAS_ONNX = os.path.isfile(os.path.join(MODEL_DIR, "onnx", "model.onnx"))


@pytest.mark.skipif(not HAS_ONNX, reason="Pinned ONNX MiniLM artifact not present locally")
def test_token_aware_chunking_deterministic_and_bounded():
    tok = Tokenizer.from_file(os.path.join(MODEL_DIR, "tokenizer.json"))
    cfg = TokenChunkConfig(window_tokens=224, overlap_tokens=32, special_tokens_reserved=2)
    text = "Newton's second law states that force equals mass times acceleration F = ma. " * 40
    c1 = chunk_record_tokens(
        text=text,
        learning_content_id="lc-1",
        parent_chunk_id="doc_test_p1",
        tokenizer=tok,
        base_metadata={"section_role": "BODY", "classification_status": "VERIFIED"},
        config=cfg,
    )
    c2 = chunk_record_tokens(
        text=text,
        learning_content_id="lc-1",
        parent_chunk_id="doc_test_p1",
        tokenizer=tok,
        base_metadata={"section_role": "BODY", "classification_status": "VERIFIED"},
        config=cfg,
    )
    assert len(c1) >= 2
    assert [c.chunk_id for c in c1] == [c.chunk_id for c in c2]
    assert [c.content_hash for c in c1] == [c.content_hash for c in c2]
    assert all(c.token_count <= cfg.window_tokens for c in c1)
    assert all(c.metadata["parent_chunk_id"] == "doc_test_p1" for c in c1)


def test_aggregate_chunks_deduplicates_parent_ids():
    ranked = [
        {"chunk_id": "p1#c001", "score": 0.9, "metadata": {"parent_chunk_id": "p1"}},
        {"chunk_id": "p1#c000", "score": 0.8, "metadata": {"parent_chunk_id": "p1"}},
        {"chunk_id": "p2#c000", "score": 0.7, "metadata": {"parent_chunk_id": "p2"}},
    ]
    agg = aggregate_chunks_to_parents(ranked, top_k=5)
    assert [a["chunk_id"] for a in agg] == ["p1", "p2"]
    assert agg[0]["matched_subchunk_id"] == "p1#c001"


@pytest.mark.skipif(not HAS_ONNX, reason="Pinned ONNX MiniLM artifact not present locally")
def test_onnx_embedding_runtime_contract_and_invariance():
    model = OnnxMiniLMEmbeddingModel(model_dir=MODEL_DIR, max_length=224, batch_size=4, intra_op_num_threads=2)
    q = model.embed_query("Kinetic energy equals half mass times velocity squared")
    assert q.shape == (384,)
    assert q.dtype == np.float32
    assert np.all(np.isfinite(q))
    assert abs(float(np.linalg.norm(q)) - 1.0) < 1e-4

    batch = model.embed_documents([
        "Kinetic energy equals half mass times velocity squared",
        "ગતિ ઊર્જા અને વેગમાનનો નિયમ",
        "गतिज ऊर्जा का सूत्र",
    ])
    assert batch.shape == (3, 384)
    assert np.all(np.isfinite(batch))
    assert float(np.dot(q, batch[0])) > 0.9999

    q_repeat = model.embed_query("Kinetic energy equals half mass times velocity squared")
    assert np.allclose(q, q_repeat, atol=1e-6)

    with pytest.raises(ValueError):
        model.embed_query("   ")


@pytest.mark.skipif(not HAS_ONNX, reason="Pinned ONNX MiniLM artifact not present locally")
def test_faiss_bundle_atomic_save_and_fingerprint_validation():
    model = OnnxMiniLMEmbeddingModel(model_dir=MODEL_DIR, max_length=224, batch_size=2, intra_op_num_threads=2)
    meta = model.get_artifact_metadata()
    vecs = model.embed_documents(["Coulomb law force", "Organic chemistry alkanes"])
    store = FAISSStore(dimension=384, use_cosine_similarity=True)
    store.add(vecs, [{"chunk_id": "c1"}, {"chunk_id": "c2"}])
    chunk_cfg = {"window_tokens": 224, "overlap_tokens": 32}

    with tempfile.TemporaryDirectory() as tmp:
        bundle_dir = os.path.join(tmp, "faiss_bundle")
        save_faiss_bundle_atomic(
            output_dir=bundle_dir,
            store=store,
            corpus_fingerprint="FP_TEST_1",
            artifact_metadata=meta,
            chunking_config=chunk_cfg,
        )
        loaded = load_faiss_bundle_verified(
            bundle_dir=bundle_dir,
            expected_corpus_fingerprint="FP_TEST_1",
            expected_model_sha256=meta["model_sha256"],
            expected_tokenizer_sha256=meta["tokenizer_sha256"],
            expected_chunking_config=chunk_cfg,
        )
        assert loaded.index.ntotal == 2
        with pytest.raises(ValueError, match="corpus_fingerprint mismatch"):
            load_faiss_bundle_verified(
                bundle_dir=bundle_dir,
                expected_corpus_fingerprint="WRONG_FP",
                expected_model_sha256=meta["model_sha256"],
                expected_tokenizer_sha256=meta["tokenizer_sha256"],
                expected_chunking_config=chunk_cfg,
            )
