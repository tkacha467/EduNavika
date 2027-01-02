import hashlib
import os
from typing import Any, Dict, List, Optional
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from backend.app.retrieval.embeddings.base import EmbeddingModel


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class OnnxMiniLMEmbeddingModel(EmbeddingModel):
    def __init__(
        self,
        model_dir: str,
        onnx_relative_path: str = "onnx/model.onnx",
        model_id: str = "sentence-transformers/all-MiniLM-L6-v2",
        model_revision: str = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        max_length: int = 224,
        batch_size: int = 16,
        intra_op_num_threads: int = 4,
        inter_op_num_threads: int = 1,
        expected_dimension: int = 384,
    ):
        self.model_dir = model_dir
        self.onnx_path = os.path.join(model_dir, onnx_relative_path)
        self.tokenizer_path = os.path.join(model_dir, "tokenizer.json")
        self.model_id = model_id
        self.model_revision = model_revision
        self.onnx_relative_path = onnx_relative_path
        self.max_length = max_length
        self.batch_size = batch_size
        self.intra_op_num_threads = intra_op_num_threads
        self.inter_op_num_threads = inter_op_num_threads
        self._dimension = expected_dimension
        self._session: Optional[ort.InferenceSession] = None
        self._tokenizer: Optional[Tokenizer] = None
        self._input_names: List[str] = []
        self._output_name: str = ""
        self._output_is_pooled: bool = False

    @property
    def dimension(self) -> int:
        return self._dimension

    def _ensure_loaded(self) -> None:
        if self._session is not None and self._tokenizer is not None:
            return
        if not os.path.isfile(self.onnx_path):
            raise FileNotFoundError(f"ONNX model artifact not found: {self.onnx_path}")
        if not os.path.isfile(self.tokenizer_path):
            raise FileNotFoundError(f"Tokenizer artifact not found: {self.tokenizer_path}")

        tokenizer = Tokenizer.from_file(self.tokenizer_path)
        tokenizer.enable_truncation(max_length=self.max_length)
        tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = self.intra_op_num_threads
        opts.inter_op_num_threads = self.inter_op_num_threads
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

        session = ort.InferenceSession(
            self.onnx_path,
            sess_options=opts,
            providers=["CPUExecutionProvider"],
        )
        self._input_names = [inp.name for inp in session.get_inputs()]
        out_meta = session.get_outputs()[0]
        self._output_name = out_meta.name
        self._output_is_pooled = len(out_meta.shape) == 2
        self._tokenizer = tokenizer
        self._session = session

    def get_artifact_metadata(self) -> Dict[str, Any]:
        return {
            "model_id": self.model_id,
            "model_revision": self.model_revision,
            "onnx_relative_path": self.onnx_relative_path,
            "model_sha256": _sha256_file(self.onnx_path),
            "tokenizer_sha256": _sha256_file(self.tokenizer_path),
            "dimension": self._dimension,
            "max_length": self.max_length,
            "batch_size": self.batch_size,
            "intra_op_num_threads": self.intra_op_num_threads,
            "inter_op_num_threads": self.inter_op_num_threads,
            "provider": "CPUExecutionProvider",
        }

    def _encode_batch(self, texts: List[str]) -> np.ndarray:
        self._ensure_loaded()
        assert self._tokenizer is not None and self._session is not None
        encodings = self._tokenizer.encode_batch(texts)
        input_ids = np.array([e.ids for e in encodings], dtype=np.int64)
        attention_mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        feed: Dict[str, np.ndarray] = {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
        }
        if "token_type_ids" in self._input_names:
            feed["token_type_ids"] = np.array([e.type_ids for e in encodings], dtype=np.int64)

        raw = self._session.run([self._output_name], feed)[0].astype(np.float32)
        if self._output_is_pooled:
            pooled = raw
        else:
            mask_expanded = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
            summed = np.sum(raw * mask_expanded, axis=1)
            denom = np.clip(np.sum(mask_expanded, axis=1), a_min=1e-9, a_max=None)
            pooled = summed / denom

        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        norms = np.clip(norms, a_min=1e-12, a_max=None)
        normalized = (pooled / norms).astype(np.float32)

        if normalized.shape[1] != self._dimension:
            raise ValueError(f"Unexpected embedding dimension {normalized.shape[1]} != {self._dimension}")
        if not np.all(np.isfinite(normalized)):
            raise ValueError("Non-finite values encountered in ONNX embeddings")
        return normalized

    def embed_query(self, query: str) -> np.ndarray:
        if not query or not query.strip():
            raise ValueError("Query text must be non-empty")
        return self._encode_batch([query])[0]

    def embed_documents(self, documents: List[str]) -> np.ndarray:
        if not documents:
            return np.empty((0, self._dimension), dtype=np.float32)
        cleaned = [d if d and d.strip() else " " for d in documents]
        batches: List[np.ndarray] = []
        for start in range(0, len(cleaned), self.batch_size):
            batches.append(self._encode_batch(cleaned[start : start + self.batch_size]))
        return np.vstack(batches).astype(np.float32)
