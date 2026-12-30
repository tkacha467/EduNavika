"""
Dataset & Curriculum Portability Helpers (PR-05.8).

Ensures repository-relative POSIX paths, traversal safety, and canonical
Standard 11-12 Science manifest verification across Windows and Linux/Docker hosts.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[4]
_PLACEHOLDER_RE = re.compile(r"-\s*Topic\s+\d+\s*$", re.IGNORECASE)


def to_portable_path(path: Path | str, repo_root: Path = DEFAULT_REPO_ROOT) -> str:
    """Convert a path inside repo_root to a portable POSIX relative path."""
    root_resolved = repo_root.resolve()
    p = Path(path)
    resolved = p.resolve() if p.is_absolute() else (root_resolved / p).resolve()
    try:
        rel = resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"Path escapes repository root: {path}") from exc
    return rel.as_posix()


def resolve_portable_path(path_or_rel: str | Path, repo_root: Path = DEFAULT_REPO_ROOT) -> Path:
    """Resolve a portable relative path safely within repo_root."""
    root_resolved = repo_root.resolve()
    p = Path(str(path_or_rel).replace("\\", "/"))
    candidate = p.resolve() if p.is_absolute() else (root_resolved / p).resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"Path traversal outside repository root rejected: {path_or_rel}") from exc
    return candidate


def validate_canonical_manifest_portability(
    manifest_path: Optional[Path] = None,
    repo_root: Path = DEFAULT_REPO_ROOT,
) -> Dict[str, Any]:
    """Validate canonical_curriculum_manifest_v2.json for scope, UUID uniqueness, and zero visible placeholders."""
    target = manifest_path or (repo_root / "data/curriculum/canonical_curriculum_manifest_v2.json")
    data = json.loads(target.read_text(encoding="utf-8"))
    topics: List[Dict[str, Any]] = data.get("topics", [])

    seen_uuids: Set[str] = set()
    duplicate_uuids: List[str] = []
    std9_10_topics: List[str] = []
    visible_placeholders: List[str] = []
    visible_count = 0

    for t in topics:
        tid = str(t.get("id") or t.get("topic_id") or "")
        if tid in seen_uuids:
            duplicate_uuids.append(tid)
        elif tid:
            seen_uuids.add(tid)

        grade = t.get("grade")
        if grade in (9, 10):
            std9_10_topics.append(tid)

        if t.get("student_visible", True) is True:
            visible_count += 1
            title = str(t.get("title") or "")
            if _PLACEHOLDER_RE.search(title):
                visible_placeholders.append(tid)

    return {
        "manifest_path": to_portable_path(target, repo_root),
        "total_topics": len(topics),
        "visible_topics": visible_count,
        "unique_uuids": len(seen_uuids),
        "duplicate_uuids_count": len(duplicate_uuids),
        "std9_10_topics_count": len(std9_10_topics),
        "visible_placeholders_count": len(visible_placeholders),
        "valid": (
            len(topics) > 0
            and len(duplicate_uuids) == 0
            and len(std9_10_topics) == 0
            and len(visible_placeholders) == 0
        ),
    }


def build_portable_dataset_bundle(repo_root: Path = DEFAULT_REPO_ROOT) -> Dict[str, Any]:
    """Return portable relative paths and SHA-256 verification for core curriculum and demo assets."""
    tracked_assets = [
        "data/curriculum/canonical_curriculum_manifest_v2.json",
        "data/demo/edunavika_final_rc.db",
    ]
    entries: List[Dict[str, Any]] = []
    for rel in tracked_assets:
        p = resolve_portable_path(rel, repo_root)
        exists = p.exists()
        entries.append({
            "portable_path": rel,
            "exists": exists,
            "size_bytes": p.stat().st_size if exists else 0,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest() if exists else None,
        })
    return {"repo_root_portable": ".", "assets": entries}


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="EduNavika Dataset & Curriculum Portability CLI")
    parser.add_argument("--validate-manifest", action="store_true", help="Validate canonical curriculum manifest")
    parser.add_argument("--bundle", action="store_true", help="Verify portable dataset bundle SHA-256s")
    args = parser.parse_args()

    out: Dict[str, Any] = {}
    if args.validate_manifest or (not args.validate_manifest and not args.bundle):
        out["manifest_validation"] = validate_canonical_manifest_portability()
    if args.bundle:
        out["portable_bundle"] = build_portable_dataset_bundle()
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
