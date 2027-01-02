from datetime import datetime, timezone
import hashlib
import json
import os
import shutil
from typing import Any, Dict, List
import numpy as np
from backend.app.retrieval.vector_store.faiss_store import FAISSStore


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def save_faiss_bundle_atomic(
    *,
    output_dir: str,
    store: FAISSStore,
    corpus_fingerprint: str,
    artifact_metadata: Dict[str, Any],
    chunking_config: Dict[str, Any],
) -> Dict[str, Any]:
    parent = os.path.dirname(os.path.abspath(output_dir))
    os.makedirs(parent, exist_ok=True)
    tmp_dir = f"{output_dir}.tmp"
    if os.path.exists(tmp_dir):
        shutil.rmtree(tmp_dir)
    os.makedirs(tmp_dir, exist_ok=True)

    store.save(tmp_dir)
    index_path = os.path.join(tmp_dir, "index.faiss")
    meta_path = os.path.join(tmp_dir, "metadata.json")
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "corpus_fingerprint": corpus_fingerprint,
        "vector_count": int(store.index.ntotal),
        "embedding_dimension": int(store.dimension),
        "index_type": "IndexFlatIP",
        "use_cosine_similarity": bool(store.use_cosine_similarity),
        "index_sha256": _sha256_file(index_path),
        "metadata_sha256": _sha256_file(meta_path),
        "model": artifact_metadata,
        "chunking": chunking_config,
    }
    with open(os.path.join(tmp_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)
    os.replace(tmp_dir, output_dir)
    return manifest


def load_faiss_bundle_verified(
    *,
    bundle_dir: str,
    expected_corpus_fingerprint: str,
    expected_model_sha256: str,
    expected_tokenizer_sha256: str,
    expected_chunking_config: Dict[str, Any],
) -> FAISSStore:
    manifest_path = os.path.join(bundle_dir, "manifest.json")
    index_path = os.path.join(bundle_dir, "index.faiss")
    meta_path = os.path.join(bundle_dir, "metadata.json")
    if not (os.path.isfile(manifest_path) and os.path.isfile(index_path) and os.path.isfile(meta_path)):
        raise FileNotFoundError(f"Incomplete FAISS bundle in {bundle_dir}")

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    if manifest.get("corpus_fingerprint") != expected_corpus_fingerprint:
        raise ValueError("FAISS bundle corpus_fingerprint mismatch")
    if manifest.get("model", {}).get("model_sha256") != expected_model_sha256:
        raise ValueError("FAISS bundle model_sha256 mismatch")
    if manifest.get("model", {}).get("tokenizer_sha256") != expected_tokenizer_sha256:
        raise ValueError("FAISS bundle tokenizer_sha256 mismatch")
    if manifest.get("chunking") != expected_chunking_config:
        raise ValueError("FAISS bundle chunking configuration mismatch")
    if _sha256_file(index_path) != manifest.get("index_sha256"):
        raise ValueError("FAISS index file checksum mismatch")
    if _sha256_file(meta_path) != manifest.get("metadata_sha256"):
        raise ValueError("FAISS metadata file checksum mismatch")

    store = FAISSStore(dimension=int(manifest["embedding_dimension"]), use_cosine_similarity=True)
    store.load(bundle_dir)
    return store
