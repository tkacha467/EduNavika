"""EduNavika — Standalone Recovery Package Verifier & Isolated Stager.

Stdlib-only utility that validates an EduNavika_Recovery/ package's manifest,
SHA-256 checksums, path safety, and SQLite integrity before staging artifacts
into an isolated incoming directory (default: data/recovery/incoming/).
Never overwrites live databases or executes recovered scripts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
from typing import Any, Dict, List


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _validate_safe_rel(rel_str: str) -> Path:
    p = Path(rel_str)
    if p.is_absolute() or ".." in p.parts or rel_str.startswith("/") or rel_str.startswith("\\"):
        raise ValueError(f"Unsafe path rejected: {rel_str}")
    return p


def _verify_sqlite(path: Path) -> Dict[str, Any]:
    conn = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True)
    try:
        integ = [r[0] for r in conn.execute("PRAGMA integrity_check").fetchall()]
        fks = conn.execute("PRAGMA foreign_key_check").fetchall()
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
    finally:
        conn.close()
    if integ != ["ok"] or fks:
        raise RuntimeError(f"SQLite integrity/FK check failed for {path.name}: integrity={integ}, fk={fks}")
    return {"integrity_check": integ[0], "foreign_key_violations": len(fks), "table_count": len(tables)}


def verify_and_stage(package_dir: Path, staging_dir: Path, dry_run: bool = False) -> Dict[str, Any]:
    package_dir = package_dir.resolve()
    manifest_path = package_dir / "transfer_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing transfer_manifest.json in {package_dir}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    artifacts: List[Dict[str, Any]] = manifest.get("artifacts", [])

    expected_export_rels = set()
    verified_items: List[Dict[str, Any]] = []
    errors: List[str] = []

    for art in artifacts:
        exp_rel = art.get("export_relative_path", "")
        dst_rel = art.get("destination_recovery_path", "")
        try:
            _validate_safe_rel(exp_rel)
            _validate_safe_rel(dst_rel)
        except ValueError as exc:
            errors.append(str(exc))
            continue

        expected_export_rels.add(Path(exp_rel).as_posix())
        src_file = (package_dir / exp_rel).resolve()
        if not str(src_file).startswith(str(package_dir)):
            errors.append(f"Path traversal detected for {exp_rel}")
            continue
        if not src_file.is_file():
            errors.append(f"Missing artifact file: {exp_rel}")
            continue

        actual_sha = _sha256_file(src_file)
        if actual_sha != art.get("sha256"):
            errors.append(f"Checksum mismatch for {exp_rel}: expected {art.get('sha256')}, got {actual_sha}")
            continue

        sqlite_info = None
        if art.get("is_sqlite") or src_file.suffix.lower() == ".db":
            try:
                sqlite_info = _verify_sqlite(src_file)
            except Exception as exc:
                errors.append(str(exc))
                continue

        verified_items.append({"export_relative_path": exp_rel, "destination_recovery_path": dst_rel, "src_file": src_file, "sqlite": sqlite_info})

    # Detect unexpected files under assets/ before opening SQLite connections
    expected_from_manifest = {Path(a.get("export_relative_path", "")).as_posix() for a in artifacts}
    assets_dir = package_dir / "assets"
    unexpected: List[str] = []
    if assets_dir.is_dir():
        for f in assets_dir.rglob("*"):
            if f.is_file():
                rel_from_pkg = f.relative_to(package_dir).as_posix()
                if rel_from_pkg not in expected_from_manifest:
                    unexpected.append(rel_from_pkg)
    if unexpected:
        raise RuntimeError(f"Package validation failed:\n- Unexpected files in package assets/: {unexpected}")
    if errors:
        raise RuntimeError("Package validation failed:\n- " + "\n- ".join(errors))

    staged_files: List[str] = []
    if not dry_run:
        staging_dir = staging_dir.resolve()
        staging_dir.mkdir(parents=True, exist_ok=True)
        for item in verified_items:
            target = (staging_dir / item["destination_recovery_path"]).resolve()
            if not str(target).startswith(str(staging_dir)):
                raise ValueError(f"Staging path traversal rejected: {target}")
            if target.exists():
                raise FileExistsError(f"Refusing to overwrite existing staged file: {target}")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item["src_file"], target)
            staged_files.append(item["destination_recovery_path"])

    return {
        "dry_run": dry_run,
        "package_dir": str(package_dir),
        "staging_dir": str(staging_dir),
        "verified_count": len(verified_items),
        "staged_count": len(staged_files),
        "missing_assets_reported": manifest.get("missing_assets", []),
        "status": "PASS",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="EduNavika Recovery Package Verifier & Stager")
    parser.add_argument("--package-dir", required=True, help="Path to EduNavika_Recovery directory")
    parser.add_argument("--staging-dir", default="data/recovery/incoming", help="Isolated staging destination")
    parser.add_argument("--dry-run", action="store_true", help="Validate package without staging files")
    args = parser.parse_args()

    try:
        res = verify_and_stage(Path(args.package_dir), Path(args.staging_dir), dry_run=args.dry_run)
        print(json.dumps(res, indent=2))
        return 0
    except Exception as exc:
        print(f"[ERROR] Verification failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
