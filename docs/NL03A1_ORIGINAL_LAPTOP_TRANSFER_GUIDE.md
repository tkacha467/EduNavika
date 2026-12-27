# EduNavika — Original Laptop Asset Transfer Guide (NL-03A.1)

Use this guide on the **original laptop** to safely export missing educational assets (without `.env`, secrets, `edunavika.db`, or student PII), transfer `EduNavika_Recovery/` via an external drive or encrypted LAN copy, and verify it on the **new laptop** (`D:\EduNavika`).

---

## Step 1 — Original Laptop: Dry-Run Inventory (Executed Manually on Original Laptop)
```powershell
cd D:\EduNavika
python scripts/migration/export_edunavika_assets.py --source-dir D:\EduNavika --export-dir E:\Transfer --dry-run
```
*(Review `found_count`, `missing_assets`, and `restricted_assets`.)*

## Step 2 — Original Laptop: Verified Read-Only Export
```powershell
cd D:\EduNavika
python scripts/migration/export_edunavika_assets.py --source-dir D:\EduNavika --export-dir E:\Transfer
```
This creates `E:\Transfer\EduNavika_Recovery\` containing `assets/`, `transfer_manifest.json`, `checksums.sha256`, `export_report.json`, and `RECOVERY_README.md`.

## Step 3 — New Laptop: Verify Package & Stage to Isolated `data/recovery/incoming/`
```powershell
cd D:\EduNavika
.\.venv\Scripts\python.exe scripts/migration/verify_edunavika_assets.py --package-dir E:\Transfer\EduNavika_Recovery --dry-run
.\.venv\Scripts\python.exe scripts/migration/verify_edunavika_assets.py --package-dir E:\Transfer\EduNavika_Recovery --staging-dir data/recovery/incoming
```

## Step 4 — New Laptop: Inspect Isolated Recovered Staging DB (Read-Only)
```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('file:data/recovery/incoming/data/ce3b_staging.db?mode=ro', uri=True); print('INTEGRITY:', c.execute('PRAGMA integrity_check').fetchall()); print('VOLUMES:', c.execute('SELECT COUNT(*) FROM textbook_volumes').fetchone()[0]); print('PASSAGES:', c.execute('SELECT COUNT(*) FROM learning_contents').fetchone()[0]); c.close()"
```
> **Important:** `verify_edunavika_assets.py` stages files into `data/recovery/incoming/` and **never** overwrites `data/edunavika_runtime.db` or `edunavika.db`.
