# EduNavika — SYNC-03 Dependency Environment Report

## 1. Isolated Python Environment (`D:\EduNavika_Integration\.venv`)

- **Interpreter:** `Python 3.11.9` (upgraded `pip` to `26.3.1`).
- **Isolation:** Created strictly inside `D:\EduNavika_Integration\.venv`. Original `D:\EduNavika\.venv` was **never modified** (verified via `pip freeze` SHA-256).
- **Installed packages count:** `55` core runtime & testing packages (including `fastapi`, `uvicorn[standard]`, `pydantic[email]`, `pydantic-settings`, `sqlalchemy`, `alembic`, `psycopg[binary]`, `pytest`, `httpx`, `python-dotenv`, `passlib[bcrypt]`, `bcrypt<4.1.0`, `PyJWT`, `pypdf`, `fonttools`, `pypdfium2`, `chardet`, `requests`, `sympy`, `antlr4-python3-runtime==4.11.0`, `pgvector==0.4.2`, `rank-bm25==0.2.2`, `numpy`, `ruff`).
- **Deferred optional/heavy packages (intentionally not installed in SYNC-03):** `rapidocr-onnxruntime`, `rapid_latex_ocr`, `pymupdf==1.27.2`, `faiss-cpu==1.13.2`, and `requirements-research.txt` (`scikit-learn`, `xgboost`, `lightgbm`, `joblib`). Zero deep-learning frameworks, embedding models, or LLM weights were downloaded.
- **`pip check`:** `No broken requirements found.` (exit code `0`).

## 2. Isolated Frontend Environment (`D:\EduNavika_Integration\frontend\node_modules`)

- **Command:** `npm ci` (exit code `0`).
- **Result:** `added 54 packages, and audited 55 packages in 5s`.
- **Lockfile:** `package-lock.json` preserved unchanged (no `npm audit fix --force`).
- **Audit advisory note:** `npm ci` reported `6 vulnerabilities (3 moderate, 3 critical)` in devDependencies. No uncontrolled upgrades were performed in SYNC-03.
