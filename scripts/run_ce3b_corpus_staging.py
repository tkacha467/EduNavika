"""
Phase CE.3B Batch 3: Resumable Sequential 13-Textbook Controlled Staging Runner.

Uses dedicated Alembic-managed staging database `data/ce3b_staging.db`.
NEVER writes to protected `edunavika.db`.
"""

from __future__ import annotations

from collections import Counter
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sys
import time

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, "D:/EduNavika")

from backend.app.ingestion.batch_staging_service import BatchIngestionCoordinator
from backend.app.ingestion.content_eligibility import ContentUsagePurpose
from backend.app.ingestion.scientific_recovery_service import ScientificRecoveryService
from backend.app.models.textbook_models import TextbookPageRecord, TextbookVolume
from backend.app.retrieval.lexical.bm25 import BM25Retriever


STAGING_DB = Path("D:/EduNavika/data/ce3b_staging.db")
MANIFEST_IN = Path("D:/EduNavika/data/processed/reports/ce3a_13_textbooks_staging_manifest.json")
MANIFEST_OUT = Path("D:/EduNavika/data/processed/reports/ce3b_13_books_corpus_manifest.json")

SUBJECT_CODE_MAP = {
    (11, "Physics"): "PHY11",
    (11, "Chemistry"): "CHE11",
    (11, "Mathematics"): "MAT11",
    (11, "Biology"): "BIO11",
    (12, "Physics"): "PHY12",
    (12, "Chemistry"): "CHE12",
    (12, "Mathematics"): "MAT12",
    (12, "Biology"): "BIO12",
}

BOOK_RETRIEVAL_QUERIES = {
    (11, "Physics", "Part 1"): "dimensional analysis significant figures Newton law",
    (11, "Physics", "Part 2"): "stress strain Young modulus thermodynamics waves",
    (11, "Chemistry", "Part 1"): "mole concept atomic structure chemical bonding",
    (11, "Chemistry", "Part 2"): "redox reactions organic chemistry hydrocarbons",
    (11, "Mathematics", "Combined/Single"): "trigonometric functions binomial theorem conic sections",
    (11, "Biology", "Combined/Single"): "cell cycle photosynthesis plant growth respiration",
    (12, "Physics", "Part 1"): "electric charge Gauss law electromagnetic induction",
    (12, "Physics", "Part 2"): "ray optics diffraction photoelectric effect semiconductor",
    (12, "Chemistry", "Part 1"): "solutions electrochemistry chemical kinetics coordination",
    (12, "Chemistry", "Part 2"): "haloalkanes alcohols aldehydes carboxylic acids biomolecules",
    (12, "Mathematics", "Part 1"): "matrices determinants continuity differentiability",
    (12, "Mathematics", "Part 2"): "integrals differential equations vectors probability",
    (12, "Biology", "Combined/Single"): "inheritance DNA replication biotechnology ecosystem",
}


class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def _peak_rss_mb() -> float:
    try:
        pmc = _PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(pmc)
        hproc = ctypes.windll.kernel32.GetCurrentProcess()
        if ctypes.windll.kernel32.K32GetProcessMemoryInfo(hproc, ctypes.byref(pmc), pmc.cb):
            return round(pmc.PeakWorkingSetSize / (1024 * 1024), 2)
    except Exception:
        pass
    return 0.0


def ensure_staging_db_migrated() -> sessionmaker:
    db_url = f"sqlite:///{STAGING_DB.as_posix()}"
    os.environ["DATABASE_URL"] = db_url
    cfg = Config("D:/EduNavika/backend/alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def main():
    t_all = time.time()
    SessionLocal = ensure_staging_db_migrated()
    manifest_in = json.loads(MANIFEST_IN.read_text(encoding="utf-8"))
    books_out = []
    agg_page_statuses: Counter[str] = Counter()
    agg_region_statuses: Counter[str] = Counter()
    agg_chapters = 0
    agg_topics = 0

    for entry in manifest_in["books"]:
        pdf_path = Path(entry["local_file_path"])
        std = entry["standard"]
        subj = entry["subject"]
        vol = entry["volume"]
        sha = entry["document_sha256"]
        subj_code = SUBJECT_CODE_MAP[(std, subj)]
        title = f"{subj} {vol} (Class {std})"

        db = SessionLocal()
        try:
            t_book = time.time()
            existing_tb = db.query(TextbookVolume).filter(TextbookVolume.document_sha256 == sha).first()
            already_pages = (
                db.query(TextbookPageRecord).filter(TextbookPageRecord.textbook_id == existing_tb.id).count()
                if existing_tb
                else 0
            )
            if existing_tb and already_pages == entry["page_count"]:
                tb_id = existing_tb.id
                resumed = True
                ch_count = 0
                tp_count = 0
            else:
                resumed = False
                res = BatchIngestionCoordinator.stage_single_book(
                    db,
                    pdf_path=pdf_path,
                    standard_grade=std,
                    subject_name=subj,
                    subject_code=subj_code,
                    title=title,
                    edition=entry["edition"],
                    volume_part=vol,
                    language=entry["language"],
                    publisher="NCERT/GSEB",
                )
                tb_id = res["textbook_id"]
                ch_count = res["chapters_reconciled"]
                tp_count = res["topics_reconciled"]
                # Bounded spatial/region quality assessment (no expensive OCR across all 2,803 pages)
                ScientificRecoveryService.recover_unresolved_pages(
                    db, textbook_id=tb_id, pdf_path=pdf_path, page_limit=None, enable_ocr=False
                )

            diag = BatchIngestionCoordinator.get_book_diagnostics(db, textbook_id=tb_id)
            p_counts = diag["page_status_counts"]
            r_counts = diag["region_status_counts"]
            for k, v in p_counts.items():
                agg_page_statuses[k] += v
            for k, v in r_counts.items():
                agg_region_statuses[k] += v
            agg_chapters += ch_count
            agg_topics += tp_count

            # Grounded retrieval check on this book's eligible corpus
            safe_docs = ScientificRecoveryService.build_safe_retrieval_corpus(
                db, textbook_id=tb_id, purpose=ContentUsagePurpose.STUDENT_LEARNING_RETRIEVAL
            )
            q = BOOK_RETRIEVAL_QUERIES.get((std, subj, vol), subj.lower())
            top_hit_page = None
            top_hit_score = 0.0
            if safe_docs:
                bm25 = BM25Retriever()
                bm25.add([d["text"] for d in safe_docs], [d["metadata"] for d in safe_docs])
                hits = bm25.search(q, top_k=1)
                if hits:
                    top_hit_page = hits[0]["metadata"]["pdf_page_number"]
                    top_hit_score = round(float(hits[0]["score"]), 3)

            elapsed_book = round(time.time() - t_book, 2)
            books_out.append(
                {
                    "book_id": entry["book_id"],
                    "textbook_id": tb_id,
                    "standard": std,
                    "subject": subj,
                    "volume": vol,
                    "edition": entry["edition"],
                    "edition_verification_status": entry["edition_verification_status"],
                    "document_sha256": sha,
                    "expected_pages": entry["page_count"],
                    "processed_pages": diag["persisted_pages"],
                    "page_status_counts": p_counts,
                    "persisted_regions": diag["persisted_regions"],
                    "region_status_counts": r_counts,
                    "publication_stage": diag["publication_stage"],
                    "resumed_from_checkpoint": resumed,
                    "elapsed_seconds": elapsed_book,
                    "retrieval_eval": {
                        "query": q,
                        "eligible_docs_indexed": len(safe_docs),
                        "top_hit_pdf_page": top_hit_page,
                        "top_hit_score": top_hit_score,
                    },
                }
            )
            print(
                f"[{len(books_out)}/13] {entry['book_id']} | {diag['persisted_pages']}/{entry['page_count']}p | "
                f"regions={diag['persisted_regions']} | safe_docs={len(safe_docs)} | hit_p={top_hit_page} | {elapsed_book}s"
            )
        finally:
            db.close()

    total_pages = sum(b["processed_pages"] for b in books_out)
    corpus_manifest = {
        "phase": "CE.3B",
        "staging_db": str(STAGING_DB).replace("\\", "/"),
        "total_books_staged": len(books_out),
        "total_physical_pages_processed": total_pages,
        "aggregate_page_status_counts": dict(agg_page_statuses),
        "aggregate_region_status_counts": dict(agg_region_statuses),
        "total_elapsed_seconds": round(time.time() - t_all, 2),
        "peak_rss_mb": _peak_rss_mb(),
        "books": books_out,
    }
    MANIFEST_OUT.write_text(json.dumps(corpus_manifest, indent=2), encoding="utf-8")
    print(f"DONE: {len(books_out)} books, {total_pages} pages, {corpus_manifest['total_elapsed_seconds']}s, peak_rss={corpus_manifest['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
