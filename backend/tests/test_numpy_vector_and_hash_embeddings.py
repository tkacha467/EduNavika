import json
import time
import numpy as np
import pytest
from backend.app.retrieval import DenseRetriever, NumpyVectorStore, get_embedding_model, get_vector_store


def test_numpy_vector_store_and_hash_embeddings_roundtrip(tmp_path):
    embedder = get_embedding_model({"provider": "local-hash", "model": "local-hash-128", "dimension": 128})
    assert embedder.dimension == 128

    q1 = embedder.embed_query("Newton second law force mass acceleration")
    q2 = embedder.embed_query("Newton second law force mass acceleration")
    assert q1.shape == (128,)
    assert np.allclose(q1, q2, atol=1e-6)

    docs = [
        "Newton second law states force equals mass times acceleration.",
        "Photosynthesis converts light energy into chemical energy in plants.",
        "Quadratic equations have roots determined by the discriminant.",
    ]
    meta = [
        {"chunk_id": "c1", "standard": 11, "subject": "Physics"},
        {"chunk_id": "c2", "standard": 11, "subject": "Biology"},
        {"chunk_id": "c3", "standard": 11, "subject": "Mathematics"},
    ]

    store = get_vector_store(dimension=128, backend="numpy", use_cosine_similarity=True)
    assert isinstance(store, NumpyVectorStore)
    assert store.search(q1, top_k=3) == []

    retriever = DenseRetriever(embedding_model=embedder, vector_store=store)
    retriever.add(docs, meta)

    hits = retriever.search("force mass acceleration", top_k=2)
    assert len(hits) == 2
    assert hits[0]["chunk_id"] == "c1"

    filtered = retriever.search("energy", top_k=2, filters={"subject": "Biology"})
    assert len(filtered) == 1
    assert filtered[0]["chunk_id"] == "c2"

    # Zero-vector handling
    zero_hits = store.search(np.zeros(128, dtype=np.float32), top_k=2)
    assert len(zero_hits) == 2
    assert all(h["score"] == 0.0 for h in zero_hits)

    # Non-finite & dimension guards
    bad_vec = np.zeros((1, 128), dtype=np.float32)
    bad_vec[0, 0] = np.nan
    with pytest.raises(ValueError, match="non-finite"):
        store.add(bad_vec, [{"chunk_id": "bad"}])
    with pytest.raises(ValueError, match="shape"):
        store.add(np.ones((1, 64), dtype=np.float32), [{"chunk_id": "bad_dim"}])

    save_dir = tmp_path / "vec_store"
    store.save(str(save_dir))
    reloaded = NumpyVectorStore(dimension=128)
    reloaded.load(str(save_dir))
    hits_reloaded = reloaded.search(q1, top_k=1)
    assert hits_reloaded[0]["chunk_id"] == "c1"

    # Corrupt index handling
    (save_dir / "metadata.json").write_text(json.dumps({"dimension": 64, "metadata": meta}), encoding="utf-8")
    with pytest.raises(ValueError, match="Corrupt"):
        reloaded.load(str(save_dir))


def test_numpy_vector_store_exact_cosine_reference():
    rng = np.random.default_rng(42)
    vecs = rng.normal(size=(50, 32)).astype(np.float32)
    q = rng.normal(size=(32,)).astype(np.float32)
    meta = [{"chunk_id": f"id_{i}", "standard": 11 if i % 2 == 0 else 12} for i in range(50)]

    store = NumpyVectorStore(dimension=32, use_cosine_similarity=True)
    store.add(vecs, meta)
    got = store.search(q, top_k=5)

    # Exact reference cosine similarity
    v_unit = vecs / np.linalg.norm(vecs, axis=1, keepdims=True)
    q_unit = q / np.linalg.norm(q)
    ref_scores = v_unit @ q_unit
    ref_top5 = np.argsort(-ref_scores, kind="stable")[:5]
    assert [g["chunk_id"] for g in got] == [f"id_{int(i)}" for i in ref_top5]
