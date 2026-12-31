"""
Stage 1.7.20: Deterministic, Content-Based Examination Asset Registry.

Classifies educational assets strictly using content validation (PDF signature,
non-empty size, page count) and explicit path rules without deleting or moving
source files. Excludes macOS metadata (`__MACOSX`, AppleDouble, `._*`) from
examination ingestion. Keeps source authenticity, extraction quality, and
publication-rights eligibility as strictly separate dimensions.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from enum import Enum
import hashlib
from pathlib import Path
import re
from typing import Any, Dict, List, Optional


class AssetCategory(str, Enum):
    EXAM_QUESTION_PAPER = "EXAM_QUESTION_PAPER"
    OFFICIAL_ANSWER_KEY = "OFFICIAL_ANSWER_KEY"
    OFFICIAL_SYLLABUS = "OFFICIAL_SYLLABUS"
    TEXTBOOK = "TEXTBOOK"
    MARKING_POLICY = "MARKING_POLICY"
    METADATA_ARTIFACT = "METADATA_ARTIFACT"
    UNKNOWN = "UNKNOWN"


class SourceVerificationStatus(str, Enum):
    OFFICIAL_SOURCE_VERIFIED = "OFFICIAL_SOURCE_VERIFIED"
    CONTENT_CORRESPONDENCE_VERIFIED = "CONTENT_CORRESPONDENCE_VERIFIED"
    UNVERIFIED = "UNVERIFIED"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"


def normalize_sha256(digest: Optional[str]) -> Optional[str]:
    """Return canonical lowercase SHA-256 hex digest (or None if empty)."""
    if not digest:
        return None
    norm = str(digest).strip().lower()
    return norm or None


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def is_macos_metadata_artifact(rel_path: str) -> bool:
    parts = rel_path.replace("\\", "/").split("/")
    if any(p.upper() == "__MACOSX" for p in parts):
        return True
    name = parts[-1] if parts else ""
    return name.startswith("._") or name == ".DS_Store"


def validate_pdf_signature(path: Path) -> tuple[bool, Optional[str]]:
    if not path.exists():
        return False, "FILE_NOT_FOUND"
    if path.stat().st_size == 0:
        return False, "EMPTY_FILE"
    try:
        with path.open("rb") as f:
            header = f.read(8)
        if not header.startswith(b"%PDF-"):
            return False, "INVALID_PDF_SIGNATURE"
        return True, None
    except OSError as exc:
        return False, f"IO_ERROR:{type(exc).__name__}"


def stable_asset_id(rel_path: str, file_sha256: str) -> str:
    norm = rel_path.replace("\\", "/").lower()
    raw = f"{norm}:{file_sha256}".encode("utf-8")
    return "asset_" + hashlib.sha256(raw).hexdigest()[:16]


def _classify_metadata(rel_path: str) -> Dict[str, Any]:
    norm = rel_path.replace("\\", "/")
    low = norm.lower()
    year_m = re.search(r"(20\d{2})", norm)
    year = int(year_m.group(1)) if year_m else None

    if "/jee/" in low or "jee_adv" in low or "jee-adv" in low or "jee advanced" in low:
        family = "JEE_ADVANCED"
    elif "jee_main" in low or "jee-main" in low or "jee main" in low:
        family = "JEE_MAIN"
    elif "neet" in low:
        family = "NEET_UG"
    elif "std-11" in low or "std 11" in low:
        family = "GSEB_STD11"
    elif "std-12" in low or "std 12" in low:
        family = "GSEB_STD12"
    else:
        family = "UNKNOWN"

    paper_m = re.search(r"(?:paper[\s_-]*|20\d{2}_)([12])(?:_|\b)", low)
    paper_num = int(paper_m.group(1)) if paper_m else None

    if "hindi" in low:
        language = "hi"
    elif "gujarati" in low:
        language = "gu"
    else:
        language = "en"

    if is_macos_metadata_artifact(norm):
        category = AssetCategory.METADATA_ARTIFACT
    elif family in ("GSEB_STD11", "GSEB_STD12"):
        category = AssetCategory.TEXTBOOK
    elif "syllabus" in low:
        category = AssetCategory.OFFICIAL_SYLLABUS
    elif "marking" in low:
        category = AssetCategory.MARKING_POLICY
    elif any(tok in low for tok in ("answer_key", "answer-key", "final_key", "official_key")):
        category = AssetCategory.OFFICIAL_ANSWER_KEY
    elif family in ("JEE_ADVANCED", "JEE_MAIN", "NEET_UG"):
        category = AssetCategory.EXAM_QUESTION_PAPER
    else:
        category = AssetCategory.UNKNOWN

    return {
        "category": category,
        "exam_family": family,
        "exam_year": year,
        "paper_number": paper_num,
        "language": language,
    }


def _read_pdf_page_count(path: Path) -> Optional[int]:
    try:
        import fitz

        doc = fitz.open(str(path))
        count = len(doc)
        doc.close()
        return count
    except Exception:
        return None


def build_exam_asset_registry(
    root_dir: Path,
    *,
    timestamp: Optional[str] = None,
    include_page_count: bool = False,
) -> Dict[str, Any]:
    """Deterministically inventory and classify all PDFs under `root_dir` (read-only)."""
    if not root_dir.exists():
        raise FileNotFoundError(f"Dataset root does not exist: {root_dir}")

    ts = timestamp or datetime.now(timezone.utc).isoformat(timespec="seconds")
    pdf_paths = sorted(root_dir.rglob("*.pdf"), key=lambda p: str(p.relative_to(root_dir)).replace("\\", "/"))
    assets: List[Dict[str, Any]] = []
    by_hash: Dict[str, List[str]] = defaultdict(list)

    for p in pdf_paths:
        rel = str(p.relative_to(root_dir)).replace("\\", "/")
        meta = _classify_metadata(rel)
        is_macos = meta["category"] == AssetCategory.METADATA_ARTIFACT
        valid_pdf, pdf_err = (False, "MACOS_METADATA_ARTIFACT") if is_macos else validate_pdf_signature(p)
        file_hash = _sha256_file(p)
        size = p.stat().st_size
        errors: List[str] = []
        if pdf_err:
            errors.append(pdf_err)

        page_count = _read_pdf_page_count(p) if (include_page_count and valid_pdf) else None
        asset_id = stable_asset_id(rel, file_hash)
        if not is_macos and valid_pdf:
            by_hash[file_hash].append(asset_id)

        assets.append(
            {
                "asset_id": asset_id,
                "relative_path": rel,
                "sha256": file_hash,
                "size_bytes": size,
                "category": meta["category"].value,
                "exam_family": meta["exam_family"],
                "exam_year": meta["exam_year"],
                "session": None,
                "shift": None,
                "paper_number": meta["paper_number"],
                "language": meta["language"],
                "page_count": page_count,
                "source_organization": None,
                "source_url": None,
                "official_source_verification": SourceVerificationStatus.UNVERIFIED.value,
                "publication_rights_status": "UNVERIFIED",
                "extraction_status": "EXCLUDED_METADATA" if is_macos else ("VALID_PDF" if valid_pdf else "INVALID_PDF"),
                "answer_key_availability": "UNKNOWN",
                "duplicate_of": None,
                "import_eligible": False,
                "validation_errors": errors,
                "verification_evidence": None,
                "verification_timestamp": ts,
            }
        )

    # Mark deterministic duplicate relationships (first valid asset is canonical)
    duplicate_groups: Dict[str, List[str]] = {}
    for file_hash, ids in sorted(by_hash.items()):
        if len(ids) > 1:
            canonical = ids[0]
            duplicate_groups[file_hash] = ids
            for a in assets:
                if a["sha256"] == file_hash and a["asset_id"] != canonical and a["category"] != AssetCategory.METADATA_ARTIFACT.value:
                    a["duplicate_of"] = canonical

    category_counts: Dict[str, int] = {}
    family_counts: Dict[str, int] = {}
    for a in assets:
        category_counts[a["category"]] = category_counts.get(a["category"], 0) + 1
        family_counts[a["exam_family"]] = family_counts.get(a["exam_family"], 0) + 1

    return {
        "schema_version": "stage1720-v1.0",
        "root_dir": str(root_dir),
        "generated_at": ts,
        "total_files": len(assets),
        "category_counts": category_counts,
        "family_counts": family_counts,
        "duplicate_group_count": len(duplicate_groups),
        "duplicate_groups": duplicate_groups,
        "assets": assets,
    }
