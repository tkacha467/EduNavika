from dataclasses import dataclass
import hashlib
from typing import Any, Dict, List, Optional, Sequence
from tokenizers import Tokenizer


@dataclass(frozen=True)
class TokenChunkConfig:
    window_tokens: int = 224
    overlap_tokens: int = 32
    special_tokens_reserved: int = 2

    @property
    def effective_content_tokens(self) -> int:
        return self.window_tokens - self.special_tokens_reserved

    @property
    def stride_tokens(self) -> int:
        stride = self.effective_content_tokens - self.overlap_tokens
        if stride <= 0:
            raise ValueError("stride_tokens must be positive")
        return stride


@dataclass(frozen=True)
class TokenChunk:
    chunk_id: str
    parent_learning_content_id: str
    parent_chunk_id: str
    chunk_index: int
    text: str
    token_start: int
    token_end: int
    token_count: int
    char_start: int
    char_end: int
    content_hash: str
    metadata: Dict[str, Any]


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_record_tokens(
    *,
    text: str,
    learning_content_id: str,
    parent_chunk_id: str,
    tokenizer: Tokenizer,
    base_metadata: Dict[str, Any],
    config: Optional[TokenChunkConfig] = None,
) -> List[TokenChunk]:
    cfg = config or TokenChunkConfig()
    if not text or not text.strip():
        return []

    tokenizer.no_truncation()
    tokenizer.no_padding()
    enc = tokenizer.encode(text, add_special_tokens=False)
    ids = enc.ids
    offsets = enc.offsets
    total = len(ids)
    if total == 0:
        return []

    effective = cfg.effective_content_tokens
    stride = cfg.stride_tokens
    chunks: List[TokenChunk] = []
    start = 0
    idx = 0

    while start < total:
        end = min(start + effective, total)
        char_start = offsets[start][0]
        char_end = offsets[end - 1][1]
        if char_end <= char_start:
            chunk_text = tokenizer.decode(ids[start:end], skip_special_tokens=True).strip()
        else:
            chunk_text = text[char_start:char_end].strip()

        if chunk_text:
            chunk_id = f"{parent_chunk_id}#c{idx:03d}"
            tok_count = (end - start) + cfg.special_tokens_reserved
            if tok_count > cfg.window_tokens:
                raise ValueError(f"Chunk {chunk_id} exceeds window_tokens={cfg.window_tokens}: {tok_count}")
            c_hash = _sha256_text(chunk_text)
            meta = dict(base_metadata)
            meta.update(
                {
                    "chunk_id": chunk_id,
                    "parent_chunk_id": parent_chunk_id,
                    "parent_learning_content_id": learning_content_id,
                    "chunk_index": idx,
                    "token_start": start,
                    "token_end": end,
                    "token_count": tok_count,
                    "char_start": char_start,
                    "char_end": char_end,
                    "content_hash": c_hash,
                }
            )
            chunks.append(
                TokenChunk(
                    chunk_id=chunk_id,
                    parent_learning_content_id=learning_content_id,
                    parent_chunk_id=parent_chunk_id,
                    chunk_index=idx,
                    text=chunk_text,
                    token_start=start,
                    token_end=end,
                    token_count=tok_count,
                    char_start=char_start,
                    char_end=char_end,
                    content_hash=c_hash,
                    metadata=meta,
                )
            )
            idx += 1

        if end >= total:
            break
        start += stride

    return chunks


def chunk_corpus_records(
    records: Sequence[Dict[str, Any]],
    tokenizer: Tokenizer,
    config: Optional[TokenChunkConfig] = None,
) -> List[TokenChunk]:
    cfg = config or TokenChunkConfig()
    all_chunks: List[TokenChunk] = []
    for rec in records:
        all_chunks.extend(
            chunk_record_tokens(
                text=rec["content_text"],
                learning_content_id=rec["learning_content_id"],
                parent_chunk_id=rec["parent_chunk_id"],
                tokenizer=tokenizer,
                base_metadata=rec["metadata"],
                config=cfg,
            )
        )
    return all_chunks


def aggregate_chunks_to_parents(
    chunk_results: Sequence[Dict[str, Any]],
    top_k: int = 10,
) -> List[Dict[str, Any]]:
    best_by_parent: Dict[str, Dict[str, Any]] = {}
    for res in chunk_results:
        meta = res.get("metadata", {})
        parent_id = meta.get("parent_chunk_id") or res.get("chunk_id")
        if parent_id not in best_by_parent or res["score"] > best_by_parent[parent_id]["score"]:
            item = dict(res)
            item["chunk_id"] = parent_id
            item["matched_subchunk_id"] = res.get("chunk_id")
            best_by_parent[parent_id] = item
    ranked = sorted(best_by_parent.values(), key=lambda x: x["score"], reverse=True)
    return ranked[:top_k]
