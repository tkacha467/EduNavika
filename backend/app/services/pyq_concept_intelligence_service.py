"""
PYQ Concept Intelligence & Historical Statistics Service (Sprint 2 — Batch 5).

Provides:
1. Explainable syllabus-aware mapping between verified competitive PYQs and
   activated Standard 11–12 CurriculumConcept records (never Standard 10).
2. Explicit separation of lexical candidate confidence from human reviewer confirmation.
3. Normalized historical concept statistics without claiming future appearance probabilities.
"""

from __future__ import annotations

from collections import defaultdict
import re
from typing import Any, Dict, List, Optional, Set

from sqlalchemy.orm import Session

from backend.app.domain.pyq_identity import (
    detect_single_topic_fallback_ids,
    is_fallback_curriculum_mapping,
    sqlalchemy_publication_eligible_filters,
)
from backend.app.models.competitive_models import ExamPaper, Question
from backend.app.models.curriculum_models import Chapter, Standard, Subject, Topic
from backend.app.models.textbook_models import CurriculumConcept


_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "which", "what",
    "when", "where", "find", "value", "given", "following", "correct", "option",
    "two", "one", "are", "was", "were", "will", "not", "all", "can", "has", "have",
}


def _tokenize(text: str) -> Set[str]:
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {t for t in tokens if len(t) >= 3 and t not in _STOPWORDS}


_SCIENTIFIC_SYNONYMS = {
    "capacitance": ["capacitor", "dielectric", "farad", "electrostatic"],
    "inductance": ["inductor", "solenoid", "faraday", "lenz", "emf"],
    "thermodynamics": ["enthalpy", "entropy", "gibbs", "isothermal", "adiabatic", "carnot"],
    "equilibrium": ["kp", "kc", "le", "chatelier", "buffer", "ph"],
    "genetics": ["dna", "rna", "transcription", "translation", "mendel", "allele", "codon"],
    "photosynthesis": ["chloroplast", "calvin", "rubisco", "atp", "nadph", "psii"],
    "cell": ["mitosis", "meiosis", "prophase", "metaphase", "anaphase", "cytokinesis"],
    "optics": ["lens", "mirror", "refraction", "diffraction", "snell", "focal"],
    "waves": ["frequency", "wavelength", "doppler", "resonance", "shm", "oscillation"],
    "bonding": ["hybridisation", "hybridization", "vsepr", "orbital", "sigma", "dipole"],
}


def _expand_scientific_tokens(tokens: Set[str]) -> Set[str]:
    out = set(tokens)
    for k, syns in _SCIENTIFIC_SYNONYMS.items():
        if k in out or any(s in out for s in syns):
            out.add(k)
            out.update(syns)
    return out


class PYQConceptIntelligenceService:
    """Explainable PYQ-to-Standard-11/12 concept mapping and historical statistics."""

    CONFIDENCE_REVIEW_THRESHOLD = 0.45

    def __init__(self, db: Session):
        self.db = db

    def map_text_hybrid(
        self,
        *,
        question_text: str,
        corpus_items: List[Dict[str, Any]],
        min_score: float = 0.25,
        min_margin: float = 0.03,
        top_k: int = 3,
    ) -> Dict[str, Any]:
        """
        Evidence-based hybrid BM25 + Jaccard ranking with multi-skill support
        and strict confidence-based abstention. Never forces assignments.
        """
        from rank_bm25 import BM25Okapi

        if not corpus_items:
            return {"status": "UNMAPPED_ABSTAINED", "top_k": [], "verified_student_knowledge": False}

        qtoks = _expand_scientific_tokens(_tokenize(question_text))
        if not qtoks:
            return {"status": "UNMAPPED_ABSTAINED", "top_k": [], "verified_student_knowledge": False}

        docs = [sorted(_expand_scientific_tokens(set(it["tokens"]))) for it in corpus_items]
        bm25 = BM25Okapi(docs)
        bm_scores = bm25.get_scores(sorted(qtoks))
        max_bm = float(max(bm_scores)) if len(bm_scores) else 0.0

        scored = []
        for idx, it in enumerate(corpus_items):
            dtoks = set(docs[idx])
            bm_norm = (float(bm_scores[idx]) / max_bm) if max_bm > 0 else 0.0
            inter = len(qtoks & dtoks)
            jaccard = (inter / len(qtoks | dtoks)) if (qtoks or dtoks) else 0.0
            h_score = round(0.60 * bm_norm + 0.40 * jaccard, 4)
            if h_score > 0:
                scored.append((h_score, it))
        scored.sort(key=lambda x: x[0], reverse=True)

        top_candidates = [
            {
                "topic_id": c["topic_id"],
                "topic_title": c.get("topic_title", ""),
                "chapter_id": c.get("chapter_id"),
                "chapter_title": c.get("chapter_title", ""),
                "score": sc,
            }
            for sc, c in scored[:top_k]
        ]

        if not scored or scored[0][0] < min_score:
            return {
                "status": "UNMAPPED_ABSTAINED",
                "top_k": top_candidates,
                "human_review_state": "REVIEW_PENDING",
                "verified_student_knowledge": False,
            }

        top_sc, top_it = scored[0]
        sec_sc, sec_it = scored[1] if len(scored) > 1 else (0.0, None)
        margin = round(top_sc - sec_sc, 4)

        if margin >= min_margin:
            status = "MAPPED_CANDIDATE"
        elif sec_it and sec_sc >= min_score and top_it.get("chapter_id") != sec_it.get("chapter_id"):
            status = "MULTI_SKILL_CANDIDATE"
        else:
            status = "AMBIGUOUS_ABSTAINED"

        return {
            "status": status,
            "confidence": top_sc,
            "margin": margin,
            "top_k": top_candidates,
            "human_review_state": "REVIEW_PENDING",
            "verified_student_knowledge": False,
        }

    def _load_std11_12_concepts(self, subject_name: Optional[str] = None) -> List[Dict[str, Any]]:
        q = (
            self.db.query(CurriculumConcept, Topic, Chapter, Subject, Standard)
            .join(Topic, Topic.id == CurriculumConcept.topic_id)
            .join(Chapter, Chapter.id == Topic.chapter_id)
            .join(Subject, Subject.id == Chapter.subject_id)
            .join(Standard, Standard.id == Subject.standard_id)
            .filter(Standard.grade_number.in_([11, 12]), Standard.is_active == True)
        )
        if subject_name:
            q = q.filter(Subject.name.ilike(f"%{subject_name}%"))

        concepts = []
        for cc, topic, ch, subj, std in q.all():
            corpus_text = " ".join(
                filter(
                    None,
                    [cc.title, cc.learning_objective, topic.title, ch.title, subj.name],
                )
            )
            concepts.append(
                {
                    "concept_id": cc.id,
                    "topic_id": topic.id,
                    "chapter_id": ch.id,
                    "chapter_title": ch.title,
                    "subject_name": subj.name,
                    "standard_grade": std.grade_number,
                    "title": cc.title,
                    "page_reference": cc.page_reference,
                    "tokens": _tokenize(corpus_text),
                }
            )
        return concepts

    def map_question_to_concepts(
        self,
        question: Question,
        *,
        subject_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Compute explainable candidate concept mappings in Standard 11–12 only.
        Uncertain mappings are explicitly flagged NEEDS_REVIEWER_CONFIRMATION.
        """
        candidates = self._load_std11_12_concepts(subject_name=subject_hint)
        q_tokens = _tokenize(question.question_text)
        if not candidates or not q_tokens:
            return {
                "question_id": question.id,
                "primary_concept": None,
                "secondary_concepts": [],
                "mapping_method": "EXPLAINABLE_SYLLABUS_TOKEN_OVERLAP_V1",
                "mapping_confidence": 0.0,
                "reviewer_status": "NEEDS_REVIEWER_CONFIRMATION",
                "evidence_references": [],
            }

        scored: List[Dict[str, Any]] = []
        for c in candidates:
            overlap = sorted(q_tokens & c["tokens"])
            if not overlap:
                continue
            # Jaccard-weighted recall over concept tokens
            denom = max(1, min(len(q_tokens), len(c["tokens"]) + 2))
            conf = round(min(1.0, len(overlap) / denom), 4)
            scored.append(
                {
                    "concept_id": c["concept_id"],
                    "topic_id": c["topic_id"],
                    "chapter_id": c["chapter_id"],
                    "chapter_title": c["chapter_title"],
                    "subject_name": c["subject_name"],
                    "standard_grade": c["standard_grade"],
                    "title": c["title"],
                    "page_reference": c["page_reference"],
                    "confidence": conf,
                    "matched_tokens": overlap,
                }
            )

        scored.sort(key=lambda x: (-x["confidence"], x["title"]))
        primary = scored[0] if scored else None
        secondary = scored[1:3]
        top_conf = primary["confidence"] if primary else 0.0
        rev_status = (
            "CANDIDATE_HIGH_OVERLAP_NEEDS_HUMAN_AUDIT"
            if top_conf >= self.CONFIDENCE_REVIEW_THRESHOLD
            else "NEEDS_REVIEWER_CONFIRMATION"
        )

        return {
            "question_id": question.id,
            "primary_concept": primary,
            "secondary_concepts": secondary,
            "mapping_method": "EXPLAINABLE_SYLLABUS_TOKEN_OVERLAP_V1",
            "mapping_confidence": top_conf,
            "reviewer_status": rev_status,
            "evidence_references": primary["matched_tokens"] if primary else [],
        }

    def compute_historical_concept_stats(
        self,
        *,
        exam_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Compute normalized historical statistics over VERIFIED + ELIGIBLE_FOR_SCORING PYQs.
        Explicitly reports missing historical coverage and makes no future probability claims.
        """
        q = (
            self.db.query(Question, ExamPaper, Topic, Chapter, Subject, Standard)
            .join(ExamPaper, ExamPaper.id == Question.exam_paper_id)
            .join(Topic, Topic.id == Question.topic_id)
            .join(Chapter, Chapter.id == Topic.chapter_id)
            .join(Subject, Subject.id == Chapter.subject_id)
            .join(Standard, Standard.id == Subject.standard_id)
            .filter(*sqlalchemy_publication_eligible_filters(Question))
        )
        if exam_code:
            q = q.filter(ExamPaper.exam_code == exam_code)

        rows = q.all()
        fallback_topic_ids = detect_single_topic_fallback_ids([r[0] for r in rows])
        unmapped_question_count = 0
        covered_papers: Set[str] = set()
        by_topic: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {
                "topic_id": None,
                "topic_title": None,
                "chapter_title": None,
                "subject_name": None,
                "standard_grade": None,
                "verified_question_count": 0,
                "paper_ids": set(),
                "years": set(),
                "sessions": set(),
                "observed_marks_total": 0.0,
            }
        )

        for ques, paper, topic, ch, subj, std in rows:
            if is_fallback_curriculum_mapping(
                ques,
                topic,
                detected_fallback_topic_ids=fallback_topic_ids,
            ):
                unmapped_question_count += 1
                continue
            covered_papers.add(paper.id)
            entry = by_topic[topic.id]
            entry["topic_id"] = topic.id
            entry["topic_title"] = topic.title
            entry["chapter_title"] = ch.title
            entry["subject_name"] = subj.name
            entry["standard_grade"] = std.grade_number
            entry["verified_question_count"] += 1
            entry["paper_ids"].add(paper.id)
            entry["years"].add(paper.exam_year)
            entry["sessions"].add(f"{paper.exam_year} {paper.session_or_shift}")
            entry["observed_marks_total"] += 4.0 if paper.exam_code != "JEE_ADVANCED" else 3.0

        total_papers = max(1, len(covered_papers))
        concepts_out = []
        for entry in by_topic.values():
            p_cnt = len(entry["paper_ids"])
            concepts_out.append(
                {
                    "topic_id": entry["topic_id"],
                    "topic_title": entry["topic_title"],
                    "chapter_title": entry["chapter_title"],
                    "subject_name": entry["subject_name"],
                    "standard_grade": entry["standard_grade"],
                    "verified_question_count": entry["verified_question_count"],
                    "covered_paper_count": p_cnt,
                    "distinct_years": sorted(entry["years"]),
                    "sessions_shifts": sorted(entry["sessions"]),
                    "observed_marks_total": round(entry["observed_marks_total"], 2),
                    "normalized_questions_per_verified_paper": round(
                        entry["verified_question_count"] / total_papers, 4
                    ),
                }
            )
        concepts_out.sort(key=lambda x: (-x["verified_question_count"], x["topic_title"] or ""))

        return {
            "total_verified_papers_covered": len(covered_papers),
            "unmapped_question_count": unmapped_question_count,
            "concepts": concepts_out,
            "interpretation_note": (
                "Historical observed counts normalized across rights-cleared, verified papers with "
                "confirmed topic mappings only. Fallback/unmapped topics are excluded. "
                "Does not predict future examination probability or guarantee topic appearance."
            ),
        }
