"""EduNavika — Standalone Read-Only Original Laptop Asset Recovery Exporter.

Stdlib-only utility that exports authorized educational assets (P0/P1/P2)
from an original EduNavika repository into a structured EduNavika_Recovery/
package without importing backend code, touching .env/secrets, or copying
protected historical/PII databases.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple


FORBIDDEN_NAMES = frozenset({".env", "edunavika.db", "edunavika.db-wal", "edunavika.db-shm"})
RESTRICTED_PII_DBS = ("data/edunavika_runtime.db",)

# (relative_glob_or_path, priority, category, is_sqlite)
AUTHORIZED_SPECS: List[Tuple[str, str, str, bool]] = [
    ("data/ce3b_staging.db", "P0", "staging_database", True),
    ("data/manifests/canonical_curriculum_manifest.json", "P0", "curriculum_manifest", False),
    ("data/manifests/canonical_curriculum_audit.json", "P0", "curriculum_audit", False),
    ("data/manifests/id_migration_map.json", "P0", "curriculum_mapping", False),
    ("data/processed/neet_2021_quality_audit.json", "P1", "question_audit", False),
    ("data/processed/neet_2021_diagram_manifest.json", "P1", "diagram_manifest", False),
    ("data/processed/neet_2021_answer_key_reconciliation_report.json", "P1", "answer_key_audit", False),
    ("data/processed/documents", "P1", "processed_documents", False),
    ("data/processed/chunks", "P1", "processed_chunks", False),
    ("backend/static/assets/diagrams/neet_2021", "P1", "exam_diagrams", False),
    ("GSEB-Dataset/STD-11", "P1", "textbook_corpus_std11", False),
    ("GSEB-Dataset/STD-12", "P1", "textbook_corpus_std12", False),
    ("GSEB-Dataset/Dataset/Dataset/Neet", "P1", "pyq_source_pdfs", False),
    ("models/qwen2.5-0.5b-instruct-q4_k_m.gguf", "P2", "local_llm_model", False),
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_rel(base: Path, target: Path) -> str:
    rel = target.resolve().relative_to(base.resolve()).as_posix()
    if rel.startswith("/") or ".." in Path(rel).parts:
        raise ValueError(f"Unsafe relative path rejected: {rel}")
    return rel


def _is_forbidden(rel_posix: str) -> bool:
    name = Path(rel_posix).name.lower()
    if name in FORBIDDEN_NAMES or name.startswith(".env."):
        return True
    if any(part in (".git", ".venv", "node_modules", "__pycache__") for part in Path(rel_posix).parts):
        return True
    return False


def _sqlite_backup_and_verify(src: Path, dst: Path) -> Dict[str, Any]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    src_uri = f"file:{src.resolve().as_posix()}?mode=ro"
    s_conn = sqlite3.connect(src_uri, uri=True)
    try:
        d_conn = sqlite3.connect(str(dst))
        try:
            s_conn.backup(d_conn)
            d_conn.execute("PRAGMA journal_mode=DELETE")
        finally:
            d_conn.close()
    finally:
        s_conn.close()

    v_conn = sqlite3.connect(f"file:{dst.resolve().as_posix()}?mode=ro", uri=True)
    try:
        integ = [r[0] for r in v_conn.execute("PRAGMA integrity_check").fetchall()]
        fks = v_conn.execute("PRAGMA foreign_key_check").fetchall()
        tables = [
            r[0]
            for r in v_conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
        counts = {t: v_conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}
    finally:
        v_conn.close()

    if integ != ["ok"] or fks:
        raise RuntimeError(f"SQLite verification failed for {dst}: integrity={integ}, fk={fks}")
    return {"integrity_check": integ[0], "foreign_key_violations": len(fks), "table_counts": counts}


def discover_assets(source_dir: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    found: List[Dict[str, Any]] = []
    missing: List[Dict[str, Any]] = []
    for rel_spec, priority, category, is_sqlite in AUTHORIZED_SPECS:
        target = source_dir / rel_spec
        if not target.exists():
            missing.append({"relative_path": rel_spec, "priority": priority, "category": category})
            continue
        if target.is_file():
            rel = _safe_rel(source_dir, target)
            if not _is_forbidden(rel):
                found.append({"rel_path": rel, "abs_path": target, "priority": priority, "category": category, "is_sqlite": is_sqlite})
        elif target.is_dir():
            files = sorted(p for p in target.rglob("*") if p.is_file())
            if not files:
                missing.append({"relative_path": rel_spec, "priority": priority, "category": category, "reason": "empty_directory"})
                continue
            for f in files:
                rel = _safe_rel(source_dir, f)
                if not _is_forbidden(rel):
                    found.append({"rel_path": rel, "abs_path": f, "priority": priority, "category": category, "is_sqlite": f.suffix.lower() == ".db"})
    return found, missing


def export_package(source_dir: Path, export_dir: Path, dry_run: bool = False) -> Dict[str, Any]:
    source_dir = source_dir.resolve()
    if not source_dir.is_dir():
        raise FileNotFoundError(f"Source directory not found: {source_dir}")

    pkg_dir = export_dir.resolve() / "EduNavika_Recovery"
    if not dry_run and pkg_dir.exists() and any(pkg_dir.iterdir()):
        raise FileExistsError(f"Export destination already exists and is non-empty: {pkg_dir}")

    found, missing = discover_assets(source_dir)
    restricted = [
        {"relative_path": r, "exists": (source_dir / r).exists(), "reason": "Contains users/auth_sessions/student PII; requires sanitized export"}
        for r in RESTRICTED_PII_DBS
    ]

    artifacts: List[Dict[str, Any]] = []
    checksum_lines: List[str] = []

    if not dry_run:
        assets_root = pkg_dir / "assets"
        assets_root.mkdir(parents=True, exist_ok=True)
        for item in found:
            src_file: Path = item["abs_path"]
            rel_path: str = item["rel_path"]
            dst_file = assets_root / rel_path
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            sqlite_meta = None
            if item["is_sqlite"]:
                sqlite_meta = _sqlite_backup_and_verify(src_file, dst_file)
            else:
                shutil.copy2(src_file, dst_file)

            sha = _sha256_file(dst_file)
            size = dst_file.stat().st_size
            export_rel = f"assets/{rel_path}"
            checksum_lines.append(f"{sha}  {export_rel}")
            artifacts.append({
                "original_relative_path": rel_path,
                "export_relative_path": export_rel,
                "destination_recovery_path": rel_path,
                "size_bytes": size,
                "sha256": sha,
                "category": item["category"],
                "priority": item["priority"],
                "is_sqlite": item["is_sqlite"],
                "sqlite_verification": sqlite_meta,
                "validation_status": "VERIFIED",
            })

        manifest = {
            "manifest_version": "1.0.0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source_root": str(source_dir),
            "artifacts": artifacts,
            "missing_assets": missing,
            "restricted_assets": restricted,
        }
        (pkg_dir / "transfer_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        (pkg_dir / "checksums.sha256").write_text("\n".join(checksum_lines) + ("\n" if checksum_lines else ""), encoding="utf-8")
        report = {
            "dry_run": False,
            "package_dir": str(pkg_dir),
            "exported_count": len(artifacts),
            "missing_count": len(missing),
            "restricted_count": len(restricted),
        }
        (pkg_dir / "export_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        (pkg_dir / "RECOVERY_README.md").write_text(
            "# EduNavika Recovery Package\n\nVerify on the target laptop using:\n"
            "```powershell\n"
            ".\\.venv\\Scripts\\python.exe scripts/migration/verify_edunavika_assets.py --package-dir <path-to-EduNavika_Recovery>\n"
            "```\n",
            encoding="utf-8",
        )
        return report

    return {
        "dry_run": True,
        "package_dir": str(pkg_dir),
        "found_count": len(found),
        "found_paths": [x["rel_path"] for x in found],
        "missing_assets": missing,
        "restricted_assets": restricted,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="EduNavika Read-Only Educational Asset Recovery Exporter")
    parser.add_argument("--source-dir", required=True, help="Original EduNavika repository root")
    parser.add_argument("--export-dir", required=True, help="Destination parent directory for EduNavika_Recovery/")
    parser.add_argument("--dry-run", action="store_true", help="Inventory authorized assets without writing files")
    args = parser.parse_args()

    try:
        res = export_package(Path(args.source_dir), Path(args.export_dir), dry_run=args.dry_run)
        print(json.dumps(res, indent=2))
        return 0
    except Exception as exc:
        print(f"[ERROR] Export failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
