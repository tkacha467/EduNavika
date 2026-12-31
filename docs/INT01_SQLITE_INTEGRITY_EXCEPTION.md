# EduNavika — INT-01 SQLite Integrity Exception

- **Tracked sidecar:** `data/demo/edunavika_final_rc.db-shm`
- **Status:** **Historical SHM sidecar exception explicitly retained** (`55/56` unchanged — **NOT** claimed as `56/56`).
- **Evidence:** Main database (`data/demo/edunavika_final_rc.db`) and WAL log (`data/demo/edunavika_final_rc.db-wal`) SHA-256 checksums and byte sizes remain **100% identical** to the preflight baseline.
- **Likely cause:** Opening a WAL-mode SQLite DB with `mode=ro` (without `immutable=1`) during `ISHA-FINAL-SYNC` read-only auditing caused SQLite to refresh the `-shm` shared-memory index sidecar.
- **Policy:** Original preflight baseline is preserved without silent replacement. Future read-only audits of WAL-mode DBs should use `immutable=1` or inspect isolated copies.
