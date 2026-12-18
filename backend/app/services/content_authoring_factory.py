"""
Scalable Academic Content Authoring Factory & Canonical Curriculum Alias Registry (Sprint 9B).

Reuses:
- QuestionQualityValidator (12 structural checks, DRAFT-only persistence)
- AcademicReviewService.mcq_content_fingerprint (stale-review protection)
- ResearchPilotReadinessService (deterministic option rebalancing & semantic stem overlap)

All authored candidates remain DRAFT with formal_assessment_eligible=False until
independently reviewed and approved by a qualified human REVIEWER.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from sqlalchemy.orm import Session

from backend.app.domain.enums import QuestionDifficulty, QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import LearningContent, Topic
from backend.app.services.academic_review_service import AcademicReviewService
from backend.app.services.question_quality_service import QuestionQualityValidator
from backend.app.services.research_pilot_readiness_service import ResearchPilotReadinessService

# Canonical non-destructive alias registry reconciling pilot/legacy SCI-10 with science_and_technology.
CANONICAL_SUBJECT_ALIASES: Dict[str, str] = {
    "566dc91d-aef0-4d10-8cd8-9200b7ea7b66": "3bc01354-0bdc-4b5a-a9cd-dc7213616a5d",  # SCI-10 -> science_and_technology
}
CANONICAL_CHAPTER_ALIASES: Dict[str, str] = {
    "617c9902-5c30-47ef-a095-7b016af38943": "f7a40abb-4b7e-4a95-8b8f-ed1ba64e92e9",  # SCI-10 Ch.1 -> science_and_technology Ch.1
}
CANONICAL_TOPIC_ALIASES: Dict[str, str] = {
    "5a321a44-bc06-4db4-a50f-5e53f913b612": "f35b0ee4-25e9-428e-b90b-391767cc35c7",  # Pilot Ch.1 topic -> Canonical Ch.1 topic
}


class CurriculumMappingRegistry:
    """Resolves canonical curriculum IDs and aliases without mutating historical PKs/FKs."""

    @staticmethod
    def canonical_subject_id(subject_id: str) -> str:
        return CANONICAL_SUBJECT_ALIASES.get(subject_id, subject_id)

    @staticmethod
    def canonical_chapter_id(chapter_id: str) -> str:
        return CANONICAL_CHAPTER_ALIASES.get(chapter_id, chapter_id)

    @staticmethod
    def canonical_topic_id(topic_id: str) -> str:
        return CANONICAL_TOPIC_ALIASES.get(topic_id, topic_id)

    @staticmethod
    def equivalent_topic_ids(topic_id: str) -> List[str]:
        """Return all equivalent topic IDs (canonical + legacy aliases) for cross-alias checks."""
        canon = CurriculumMappingRegistry.canonical_topic_id(topic_id)
        ids = {topic_id, canon}
        for alias_id, target_id in CANONICAL_TOPIC_ALIASES.items():
            if target_id == canon:
                ids.add(alias_id)
        return sorted(ids)


@dataclass(frozen=True)
class CandidateAuthoringSpec:
    round_slot: str
    learning_objective: str
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_option: str
    explanation: str
    difficulty: QuestionDifficulty = QuestionDifficulty.MEDIUM
    language: str = "en"
    source_provenance: str = "NCERT_GSEB_STD10_CH2"
    usage_rights: str = "INTERNAL_DRAFT_PENDING_RIGHTS_CLEARANCE"


def _stem_tokens(text: str) -> Set[str]:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


class ContentAuthoringFactory:
    """Modular, idempotent DRAFT candidate authoring pipeline."""

    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def compute_spec_fingerprint(spec: CandidateAuthoringSpec) -> str:
        payload = (
            f"{spec.round_slot}|{spec.question_text}|{spec.option_a}|{spec.option_b}|"
            f"{spec.option_c}|{spec.option_d}|{spec.correct_option}|{spec.language}"
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def author_batch(
        self,
        *,
        topic_id: str,
        source_content_id: str,
        specs: Sequence[CandidateAuthoringSpec],
        batch_version: str = "sprint9b-v1.0",
        generation_model: str = "content_authoring_factory_v1",
        semantic_similarity_threshold: float = 0.75,
        rebalance_options: bool = True,
    ) -> Dict[str, Any]:
        topic = self.db.query(Topic).filter(Topic.id == topic_id).first()
        if not topic:
            raise ValueError(f"Topic '{topic_id}' not found.")
        lc = self.db.query(LearningContent).filter(LearningContent.id == source_content_id).first()
        if not lc:
            raise ValueError(f"Source LearningContent '{source_content_id}' not found.")

        alias_ids = CurriculumMappingRegistry.equivalent_topic_ids(topic_id)
        existing_rows = (
            self.db.query(MCQQuestion)
            .filter(MCQQuestion.topic_id.in_(alias_ids))
            .all()
        )
        existing_by_ver = {(r.topic_id, r.generation_version): r for r in existing_rows}
        existing_stems: List[Tuple[str, Optional[str], Set[str]]] = [
            (
                r.id,
                (r.generation_version.split(":")[1] if (r.generation_version or "").count(":") >= 2 else None),
                _stem_tokens(r.question_text),
            )
            for r in existing_rows
        ]

        created_ids: List[str] = []
        reused_ids: List[str] = []
        rejected_items: List[Dict[str, Any]] = []
        slot_counts: Dict[str, int] = {}

        for idx, spec in enumerate(specs, start=1):
            slot = spec.round_slot.strip().upper()
            slot_counts[slot] = slot_counts.get(slot, 0) + 1
            gen_ver = f"{batch_version}:{slot}:{idx:02d}"

            # Idempotency check by (topic_id, generation_version)
            if (topic_id, gen_ver) in existing_by_ver:
                reused_ids.append(existing_by_ver[(topic_id, gen_ver)].id)
                continue

            # Semantic duplicate & cross-round overlap check
            toks = _stem_tokens(spec.question_text)
            semantic_hit = None
            for ex_id, ex_slot, ex_toks in existing_stems:
                sim = _jaccard(toks, ex_toks)
                if sim >= semantic_similarity_threshold:
                    semantic_hit = (ex_id, ex_slot, round(sim, 3))
                    break
            if semantic_hit is not None:
                rejected_items.append(
                    {
                        "index": idx,
                        "round_slot": slot,
                        "reason": "SEMANTIC_OR_CROSS_ROUND_OVERLAP",
                        "matched_id": semantic_hit[0],
                        "matched_slot": semantic_hit[1],
                        "similarity": semantic_hit[2],
                    }
                )
                continue

            # Structural validation + DRAFT-only creation via QuestionQualityValidator
            q = QuestionQualityValidator.create_draft_candidate(
                self.db,
                topic_id=topic_id,
                question_text=spec.question_text,
                option_a=spec.option_a,
                option_b=spec.option_b,
                option_c=spec.option_c,
                option_d=spec.option_d,
                correct_option=spec.correct_option,
                explanation=f"{spec.explanation.strip()} [Provenance: {spec.source_provenance}; Rights: {spec.usage_rights}]",
                source_content_id=source_content_id,
                language=spec.language,
                learning_objective=spec.learning_objective,
                generation_model=generation_model,
                generation_version=gen_ver,
                difficulty=spec.difficulty,
            )
            if rebalance_options:
                ResearchPilotReadinessService.shuffle_question_options(q, seed=f"{batch_version}:{idx:02d}")
            # Always keep DRAFT and formal_assessment_eligible=False
            q.status = QuestionStatus.DRAFT
            q.formal_assessment_eligible = False
            created_ids.append(q.id)
            existing_stems.append((q.id, slot, toks))

        self.db.flush()
        all_topic_rows = self.db.query(MCQQuestion).filter(MCQQuestion.topic_id == topic_id).all()
        ans_dist = ResearchPilotReadinessService._answer_distribution(all_topic_rows)
        bias = ResearchPilotReadinessService._has_answer_key_bias(all_topic_rows)
        near_dups = ResearchPilotReadinessService._find_near_duplicate_stems(all_topic_rows)

        return {
            "topic_id": topic_id,
            "batch_version": batch_version,
            "created_count": len(created_ids),
            "reused_count": len(reused_ids),
            "rejected_count": len(rejected_items),
            "rejected_items": rejected_items,
            "slot_counts": slot_counts,
            "answer_position_distribution": ans_dist,
            "answer_key_bias_detected": bias,
            "near_duplicate_stem_pairs": near_dups,
            "certification_status": "SCREENING_ONLY_NOT_ACADEMIC_CERTIFICATION",
            "all_candidates_draft": all(r.status == QuestionStatus.DRAFT and not r.formal_assessment_eligible for r in all_topic_rows if r.id in set(created_ids)),
            "fingerprints": {
                r.id: AcademicReviewService.mcq_content_fingerprint(r)
                for r in all_topic_rows
                if r.id in set(created_ids)
            },
        }

    def quarantine_candidate(self, question_id: str, *, reason: str) -> MCQQuestion:
        q = self.db.query(MCQQuestion).filter(MCQQuestion.id == question_id).first()
        if not q:
            raise ValueError(f"MCQQuestion '{question_id}' not found.")
        q.status = QuestionStatus.REJECTED
        q.formal_assessment_eligible = False
        q.explanation = f"{(q.explanation or '').strip()} [QUARANTINED: {reason}]".strip()
        self.db.flush()
        return q

    @staticmethod
    def export_candidate_artifact(
        *,
        specs: Sequence[CandidateAuthoringSpec],
        output_path: Path,
        topic_title: str = "Acids, Bases and Salts",
        batch_version: str = "ch2-pilot-v1",
    ) -> Dict[str, Any]:
        """Persist a reproducible, versioned JSON artifact of DRAFT candidate specs (never published)."""
        from backend.app.services.research_pilot_readiness_service import ResearchPilotReadinessService

        items: List[Dict[str, Any]] = []
        slot_counts: Dict[str, int] = {}
        ans_counts = {"A": 0, "B": 0, "C": 0, "D": 0}
        per_round_ans: Dict[str, Dict[str, int]] = {}

        # Build deterministic rebalanced options per item matching author_batch
        for idx, spec in enumerate(specs, start=1):
            slot = spec.round_slot.strip().upper()
            slot_counts[slot] = slot_counts.get(slot, 0) + 1
            opts = {"A": spec.option_a, "B": spec.option_b, "C": spec.option_c, "D": spec.option_d}
            # Deterministic shuffle matching ResearchPilotReadinessService.shuffle_question_options
            import random
            rng = random.Random(f"{batch_version}:{idx:02d}")
            keys = ["A", "B", "C", "D"]
            correct_text = opts[spec.correct_option]
            vals = [opts[k] for k in keys]
            rng.shuffle(vals)
            shuffled = dict(zip(keys, vals, strict=True))
            new_key = next(k for k, v in shuffled.items() if v == correct_text)

            ans_counts[new_key] += 1
            per_round_ans.setdefault(slot, {"A": 0, "B": 0, "C": 0, "D": 0})[new_key] += 1

            fp_payload = (
                f"{spec.question_text}|{shuffled['A']}|{shuffled['B']}|"
                f"{shuffled['C']}|{shuffled['D']}|{new_key}|{spec.language}"
            )
            fp = hashlib.sha256(fp_payload.encode("utf-8")).hexdigest()[:16]
            items.append(
                {
                    "index": idx,
                    "generation_version": f"{batch_version}:{slot}:{idx:02d}",
                    "round_slot": slot,
                    "learning_objective": spec.learning_objective,
                    "question_text": spec.question_text,
                    "options": shuffled,
                    "correct_option": new_key,
                    "explanation": spec.explanation,
                    "difficulty": spec.difficulty.value,
                    "language": spec.language,
                    "source_provenance": spec.source_provenance,
                    "usage_rights": spec.usage_rights,
                    "status": "DRAFT",
                    "formal_assessment_eligible": False,
                    "content_fingerprint": fp,
                }
            )

        canonical_json = json.dumps(items, sort_keys=True, separators=(",", ":"))
        repro_sha = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()
        artifact = {
            "artifact_version": batch_version,
            "topic_title": topic_title,
            "total_candidates": len(items),
            "slot_counts": slot_counts,
            "answer_position_distribution": ans_counts,
            "per_round_answer_distribution": per_round_ans,
            "answer_key_bias_detected": any(v > max(1, int(len(items) * 0.45)) for v in ans_counts.values()),
            "certification_status": "SCREENING_ONLY_NOT_ACADEMIC_CERTIFICATION",
            "publication_status": "DRAFT_UNPUBLISHED",
            "reproducibility_sha256": repro_sha,
            "items": items,
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(artifact, indent=2), encoding="utf-8")
        # Keep unused import warning away while reusing service constants if needed
        _ = ResearchPilotReadinessService
        return artifact


def build_acids_bases_salts_66_specs() -> List[CandidateAuthoringSpec]:
    """
    66 original NCERT/GSEB Class 10 Ch. 2 (Acids, Bases and Salts) candidate specs:
    10 R1_DIAGNOSTIC + 15 R2_GUIDED_PRACTICE + 10 R3_IMMEDIATE +
    10 R4_DELAYED + 10 R5_CONSOLIDATION + 11 RESERVE = 66.
    """
    raw: List[Tuple[str, str, str, str, str, str, str, str, QuestionDifficulty]] = [
        # --- R1_DIAGNOSTIC (10) ---
        ("R1_DIAGNOSTIC", "Identify acid-base indicators", "Which natural indicator turns reddish-brown when soap solution is applied to a stain?", "Turmeric", "Red litmus", "Phenolphthalein", "Methyl orange", "A", "Turmeric turns reddish-brown in basic soap solution.", QuestionDifficulty.EASY),
        ("R1_DIAGNOSTIC", "Recognize olfactory indicators", "Which substance loses its characteristic smell in a basic medium such as NaOH?", "Vanilla essence", "Blue litmus", "Calcium chloride", "Copper sulphate", "A", "Vanilla essence is an olfactory indicator whose odour disappears in bases.", QuestionDifficulty.EASY),
        ("R1_DIAGNOSTIC", "Predict gas evolved with metals", "When zinc granules react with dilute sulphuric acid, which gas is liberated?", "Hydrogen", "Oxygen", "Sulphur dioxide", "Carbon dioxide", "A", "Zn + H2SO4 -> ZnSO4 + H2(g).", QuestionDifficulty.EASY),
        ("R1_DIAGNOSTIC", "Identify lime-water test gas", "Passing carbon dioxide through lime water initially forms a white precipitate of:", "Calcium carbonate", "Calcium oxide", "Calcium sulphate", "Calcium bicarbonate", "A", "CO2 + Ca(OH)2 -> CaCO3(s) + H2O.", QuestionDifficulty.EASY),
        ("R1_DIAGNOSTIC", "Understand neutralization reaction", "What are the products formed when hydrochloric acid neutralizes sodium hydroxide?", "Sodium chloride and water", "Sodium oxide and hydrogen", "Chlorine gas and water", "Sodium carbonate and hydrogen", "A", "HCl + NaOH -> NaCl + H2O.", QuestionDifficulty.EASY),
        ("R1_DIAGNOSTIC", "Classify metallic oxides", "Metallic oxides that react with acids to give salt and water are generally:", "Basic oxides", "Acidic oxides", "Neutral salts", "Organic esters", "A", "Metal oxides are basic in nature.", QuestionDifficulty.EASY),
        ("R1_DIAGNOSTIC", "Interpret pH scale range", "A neutral aqueous solution at 298 K has a pH value equal to:", "7", "0", "1", "14", "A", "Pure water is neutral with pH = 7 at 298 K.", QuestionDifficulty.EASY),
        ("R1_DIAGNOSTIC", "Identify ion responsible for acidity", "Which ion is produced by all acids in aqueous solution?", "Hydrogen / hydronium ion", "Hydroxide ion", "Chloride ion", "Sodium ion", "A", "Acids dissociate in water to produce H+(aq) / H3O+ ions.", QuestionDifficulty.MEDIUM),
        ("R1_DIAGNOSTIC", "Recognize antacid chemistry", "Milk of magnesia used to relieve gastric acidity contains:", "Magnesium hydroxide", "Sodium chloride", "Potassium nitrate", "Ammonium sulphate", "A", "Mg(OH)2 is a mild base used as an antacid.", QuestionDifficulty.MEDIUM),
        ("R1_DIAGNOSTIC", "Identify plaster of Paris formula", "What is the chemical formula of Plaster of Paris?", "CaSO4.1/2H2O", "CaSO4.2H2O", "Na2CO3.10H2O", "CuSO4.5H2O", "A", "Calcium sulphate hemihydrate is Plaster of Paris.", QuestionDifficulty.MEDIUM),

        # --- R2_GUIDED_PRACTICE (15) ---
        ("R2_GUIDED_PRACTICE", "Compare litmus color changes", "A solution turns red litmus blue. Its pH is most likely:", "10", "2", "4", "6", "A", "Bases turn red litmus blue and have pH > 7.", QuestionDifficulty.EASY),
        ("R2_GUIDED_PRACTICE", "Test hydrogen gas with burning splinter", "How is the gas evolved when magnesium reacts with dilute HCl identified?", "Burns with a pop sound", "Turns lime water milky", "Relights a glowing splint", "Turns acidified dichromate green", "A", "Hydrogen burns with a characteristic pop sound.", QuestionDifficulty.EASY),
        ("R2_GUIDED_PRACTICE", "Predict reaction of metal with base", "Warming zinc with aqueous sodium hydroxide produces sodium zincate and:", "Hydrogen gas", "Oxygen gas", "Sodium metal", "Carbon monoxide", "A", "Zn + 2NaOH -> Na2ZnO2 + H2(g).", QuestionDifficulty.MEDIUM),
        ("R2_GUIDED_PRACTICE", "Distinguish carbonate vs bicarbonate", "Both Na2CO3 and NaHCO3 react with dilute HCl to evolve:", "Carbon dioxide", "Hydrogen", "Chlorine", "Nitrogen", "A", "Metal carbonates and hydrogen carbonates yield CO2 with acids.", QuestionDifficulty.EASY),
        ("R2_GUIDED_PRACTICE", "Explain excess CO2 in lime water", "Why does milky lime water turn clear when excess CO2 is bubbled through it?", "Soluble calcium hydrogen carbonate forms", "Calcium oxide precipitates", "Water evaporates rapidly", "Carbonic acid decomposes to O2", "A", "CaCO3 + H2O + CO2 -> Ca(HCO3)2 (soluble).", QuestionDifficulty.MEDIUM),
        ("R2_GUIDED_PRACTICE", "Recognize non-metallic oxide nature", "Non-metallic oxides such as CO2 and SO2 behave as:", "Acidic oxides", "Basic oxides", "Amphoteric metals", "Inert gases", "A", "Non-metal oxides react with bases to form salt and water.", QuestionDifficulty.EASY),
        ("R2_GUIDED_PRACTICE", "Explain electrical conductivity of acids", "Why does an aqueous HCl solution conduct electricity whereas dry glucose solution does not?", "HCl ionizes into H3O+ and Cl- ions", "Glucose contains metallic bonds", "HCl is covalent without ions", "Water freezes around glucose", "A", "Ions carry electric current in aqueous acid solutions.", QuestionDifficulty.MEDIUM),
        ("R2_GUIDED_PRACTICE", "Explain dry HCl gas behavior", "Why does dry HCl gas fail to change the colour of dry blue litmus paper?", "H+ ions are not generated without water", "Litmus reacts only with bases", "Dry HCl is an alkali", "Chlorine bleaches dry paper", "A", "Ionization of HCl into H3O+ requires moisture/water.", QuestionDifficulty.MEDIUM),
        ("R2_GUIDED_PRACTICE", "Practice safe acid dilution", "While diluting concentrated sulphuric acid, one should always:", "Add acid slowly to water with stirring", "Add water rapidly to concentrated acid", "Heat the acid before adding water", "Mix acid with solid NaOH directly", "A", "Adding acid to water dissipates exothermic heat safely.", QuestionDifficulty.EASY),
        ("R2_GUIDED_PRACTICE", "Compare strong vs weak acids", "At equal molar concentration, hydrochloric acid has lower pH than acetic acid because HCl:", "Ionizes completely in water", "Has a higher molecular mass", "Contains oxygen atoms", "Is insoluble in water", "A", "Strong acids dissociate completely to yield more H+ ions.", QuestionDifficulty.MEDIUM),
        ("R2_GUIDED_PRACTICE", "Identify tooth decay pH threshold", "Tooth enamel begins to corrode when mouth pH drops below:", "5.5", "7.0", "8.5", "10.0", "A", "Bacterial acid lowers mouth pH below 5.5, corroding calcium hydroxyapatite.", QuestionDifficulty.EASY),
        ("R2_GUIDED_PRACTICE", "Identify acid in nettle sting", "Stinging hair of nettle leaves injects which acid causing burning pain?", "Methanoic acid", "Hydrochloric acid", "Sulphuric acid", "Oxalic acid", "A", "Nettle leaves inject methanoic (formic) acid.", QuestionDifficulty.EASY),
        ("R2_GUIDED_PRACTICE", "Recognize chlor-alkali products", "Electrolysis of brine (aqueous NaCl) yields NaOH, hydrogen, and:", "Chlorine", "Oxygen", "Nitrogen", "Sulphur", "A", "2NaCl + 2H2O -> 2NaOH + Cl2 + H2.", QuestionDifficulty.EASY),
        ("R2_GUIDED_PRACTICE", "Identify baking soda thermal product", "Heating baking soda during cooking produces sodium carbonate, water, and:", "Carbon dioxide", "Hydrogen", "Ammonia", "Chlorine", "A", "2NaHCO3 -> Na2CO3 + H2O + CO2 (causes cake fluffiness).", QuestionDifficulty.EASY),
        ("R2_GUIDED_PRACTICE", "Observe hydrated copper sulphate", "Heating blue copper sulphate crystals turns them white because:", "Water of crystallization is lost", "Copper metal is deposited", "Sulphur sublimes away", "Carbon dioxide escapes", "A", "CuSO4.5H2O loses 5H2O on heating to become anhydrous white CuSO4.", QuestionDifficulty.EASY),

        # --- R3_IMMEDIATE (10) ---
        ("R3_IMMEDIATE", "Contrast phenolphthalein endpoint", "Phenolphthalein indicator appears pink in:", "Aqueous potassium hydroxide", "Dilute nitric acid", "Vinegar solution", "Distilled water", "A", "Phenolphthalein is colourless in acid/neutral and pink in base.", QuestionDifficulty.EASY),
        ("R3_IMMEDIATE", "Compare H+ concentration and pH", "Between solution X (pH 3) and solution Y (pH 6), which has higher H+ concentration and by what factor?", "X has 1000 times higher H+", "Y has 1000 times higher H+", "X has 2 times higher H+", "Y has 3 times higher H+", "A", "Each pH unit is a 10x change; 10^(6-3) = 1000.", QuestionDifficulty.HARD),
        ("R3_IMMEDIATE", "Predict copper oxide with HCl", "Adding dilute HCl to black copper(II) oxide gives a blue-green solution of:", "Copper(II) chloride", "Copper(I) sulphate", "Copper carbonate", "Metallic copper", "A", "CuO + 2HCl -> CuCl2 (blue-green) + H2O.", QuestionDifficulty.MEDIUM),
        ("R3_IMMEDIATE", "Classify salt from strong acid and weak base", "Ammonium chloride (NH4Cl) aqueous solution is acidic because it derives from:", "Strong acid HCl and weak base NH4OH", "Weak acid and strong base", "Strong acid and strong base", "Weak acid and weak base", "A", "Salts of strong acid + weak base hydrolyze to pH < 7.", QuestionDifficulty.MEDIUM),
        ("R3_IMMEDIATE", "Classify salt from weak acid and strong base", "Sodium carbonate aqueous solution has pH > 7 because it is formed from:", "Weak acid H2CO3 and strong base NaOH", "Strong acid and weak base", "Strong acid and strong base", "Two neutral salts", "A", "Salts of strong base + weak acid give basic solutions (pH > 7).", QuestionDifficulty.MEDIUM),
        ("R3_IMMEDIATE", "Identify acid rain pH", "Rainwater is classified as acid rain when its pH falls below:", "5.6", "7.0", "8.2", "9.5", "A", "Unpolluted rain is ~5.6-6; below 5.6 indicates acid rain.", QuestionDifficulty.EASY),
        ("R3_IMMEDIATE", "Identify bleaching powder synthesis", "Bleaching powder is manufactured by the action of chlorine on dry:", "Slaked lime Ca(OH)2", "Quicklime CaO", "Limestone CaCO3", "Gypsum CaSO4.2H2O", "A", "Ca(OH)2 + Cl2 -> Ca(ClO)2 / CaOCl2 + H2O.", QuestionDifficulty.EASY),
        ("R3_IMMEDIATE", "Recall washing soda formula", "The chemical formula of washing soda is:", "Na2CO3.10H2O", "NaHCO3", "Na2CO3.2H2O", "CaCO3.5H2O", "A", "Recrystallized sodium carbonate decahydrate is washing soda.", QuestionDifficulty.EASY),
        ("R3_IMMEDIATE", "Explain gypsum formation from PoP", "Mixing Plaster of Paris with water sets into a hard mass of:", "Gypsum", "Quicklime", "Baking soda", "Epsom salt", "A", "CaSO4.1/2H2O + 1.5H2O -> CaSO4.2H2O (gypsum).", QuestionDifficulty.EASY),
        ("R3_IMMEDIATE", "Identify natural acid in tamarind", "Which organic acid is predominantly present in tamarind?", "Tartaric acid", "Acetic acid", "Lactic acid", "Citric acid", "A", "Tamarind contains tartaric acid (also mixed with NaHCO3 in baking powder).", QuestionDifficulty.EASY),

        # --- R4_DELAYED (10) ---
        ("R4_DELAYED", "Evaluate methyl orange colour", "In an acidic solution, methyl orange indicator turns:", "Red", "Yellow", "Blue", "Colourless", "A", "Methyl orange is red in acidic medium and yellow in basic medium.", QuestionDifficulty.EASY),
        ("R4_DELAYED", "Distinguish alkali from insoluble base", "Which of the following is an alkali (water-soluble base)?", "Sodium hydroxide", "Copper(II) hydroxide", "Iron(III) hydroxide", "Zinc oxide", "A", "Water-soluble bases like NaOH and KOH are alkalis.", QuestionDifficulty.EASY),
        ("R4_DELAYED", "Order solutions by increasing acidity", "Arrange distilled water (A), lemon juice (B), and milk of magnesia (C) in order of increasing pH:", "B < A < C", "C < A < B", "A < B < C", "B < C < A", "A", "Lemon juice (acidic, ~2) < water (7) < milk of magnesia (basic, ~10).", QuestionDifficulty.MEDIUM),
        ("R4_DELAYED", "Explain dilution effect on H3O+", "When water is added to an acid solution, the concentration of H3O+ ions per unit volume:", "Decreases", "Increases", "Remains constant", "Becomes zero immediately", "A", "Dilution lowers H3O+ concentration per unit volume and raises pH toward 7.", QuestionDifficulty.EASY),
        ("R4_DELAYED", "Remediate acidic soil", "A farmer treats overly acidic soil using quicklime or slaked lime because they:", "Neutralize excess soil acidity", "Increase nitrate evaporation", "Lower soil pH further", "Precipitate atmospheric nitrogen", "A", "CaO / Ca(OH)2 are basic and neutralize acidic soil.", QuestionDifficulty.EASY),
        ("R4_DELAYED", "Identify baking powder composition", "Baking powder differs from pure baking soda because baking powder is a mixture of NaHCO3 and:", "A mild edible acid like tartaric acid", "Sodium hydroxide", "Calcium sulphate", "Ammonium chloride", "A", "Tartaric acid neutralizes bitter Na2CO3 formed on heating NaHCO3.", QuestionDifficulty.MEDIUM),
        ("R4_DELAYED", "Explain antacid action on bee sting", "Rubbing mild baking soda on a honeybee sting relieves pain because it:", "Neutralizes injected methanoic acid", "Dissolves calcium enamel", "Releases chlorine gas", "Dehydrates surrounding tissue", "A", "NaHCO3 is a mild base that neutralizes bee-sting acid.", QuestionDifficulty.EASY),
        ("R4_DELAYED", "Identify water softening salt", "Which sodium salt is used to remove permanent hardness of water?", "Washing soda", "Common salt", "Sodium nitrate", "Sodium acetate", "A", "Na2CO3 precipitates Ca2+ and Mg2+ as insoluble carbonates.", QuestionDifficulty.EASY),
        ("R4_DELAYED", "Control PoP preparation temperature", "Heating gypsum above 373 K must be avoided during Plaster of Paris manufacture because it forms:", "Dead burnt plaster (anhydrous CaSO4)", "Sodium carbonate", "Calcium hydroxide", "Hydrated copper sulphate", "A", "Overheating drives off all water, yielding anhydrous CaSO4 that does not set.", QuestionDifficulty.HARD),
        ("R4_DELAYED", "Relate pOH/OH- to basicity", "Solution P has pH 12 while solution Q has pH 9. Which statement is accurate?", "P has higher OH- concentration than Q", "Q is more basic than P", "P has more H+ than Q", "Both are acidic", "A", "Higher pH corresponds to higher OH-(aq) concentration.", QuestionDifficulty.MEDIUM),

        # --- R5_CONSOLIDATION (10) ---
        ("R5_CONSOLIDATION", "Synthesize neutralization + indicator", "Equal volumes of 0.1 M HCl and 0.1 M NaOH are mixed. Adding universal indicator gives:", "Green colour", "Dark red colour", "Deep violet colour", "Bright orange colour", "A", "Complete neutralization yields neutral NaCl(aq) at pH 7 (green).", QuestionDifficulty.MEDIUM),
        ("R5_CONSOLIDATION", "Differentiate strong vs weak electrolyte", "Two acids of identical molarity are tested with a bulb circuit; acid M glows brightly while acid N glows dimly. Acid N is:", "A weak acid with partial ionization", "A strong mineral acid", "More concentrated than M", "An alkali", "A", "Fewer mobile ions in weak acid N produce dimmer bulb glow.", QuestionDifficulty.MEDIUM),
        ("R5_CONSOLIDATION", "Trace chlor-alkali electrode products", "During brine electrolysis, which gas collects at the anode?", "Chlorine", "Hydrogen", "Oxygen only", "Carbon dioxide", "A", "Cl- oxidizes to Cl2 at the anode; H2 evolves at the cathode.", QuestionDifficulty.MEDIUM),
        ("R5_CONSOLIDATION", "Compare salt family classification", "Sodium sulphate and potassium sulphate belong to the same family of:", "Sulphate salts", "Chloride salts", "Sodium salts", "Carbonate salts", "A", "Both share the SO4^2- sulphate radical.", QuestionDifficulty.EASY),
        ("R5_CONSOLIDATION", "Predict eggshell reaction", "Crushed eggshells react with a solution to evolve a gas that turns lime water milky. The solution contains:", "Hydrochloric acid", "Sodium hydroxide", "Aqueous ethanol", "Sodium chloride", "A", "Eggshells contain CaCO3, which reacts with HCl to release CO2.", QuestionDifficulty.MEDIUM),
        ("R5_CONSOLIDATION", "Distinguish covalent H-compounds", "Alcohol and glucose contain hydrogen yet do not behave as acids in water because they:", "Do not dissociate to produce H+(aq)", "Form insoluble salts", "React explosively with litmus", "Are stronger bases than NaOH", "A", "Their C-H / O-H hydrogens do not ionize into H+ in water.", QuestionDifficulty.MEDIUM),
        ("R5_CONSOLIDATION", "Apply water of crystallization", "How many water molecules are present per formula unit of washing soda versus gypsum?", "10 in washing soda, 2 in gypsum", "2 in washing soda, 10 in gypsum", "5 in washing soda, 1 in gypsum", "7 in washing soda, 5 in gypsum", "A", "Na2CO3.10H2O has 10; CaSO4.2H2O has 2.", QuestionDifficulty.EASY),
        ("R5_CONSOLIDATION", "Evaluate moisture-proof PoP storage", "Plaster of Paris must be stored in moisture-proof containers to prevent:", "Premature setting into hard gypsum", "Evaporation into sulphur gas", "Conversion to washing soda", "Acidification of container glass", "A", "Moisture converts CaSO4.1/2H2O into non-plastic gypsum.", QuestionDifficulty.EASY),
        ("R5_CONSOLIDATION", "Diagnose antacid choice", "Why is NaOH never used as an antacid even though it neutralizes HCl?", "It is strongly corrosive to living tissue", "It fails to react with HCl", "It lowers stomach pH to 1", "It is insoluble in water", "A", "Strong alkalis like NaOH are caustic; mild bases like Mg(OH)2 are safe.", QuestionDifficulty.MEDIUM),
        ("R5_CONSOLIDATION", "Analyze universal indicator spectrum", "A student tests four liquids and records pH: milk (6.5), vinegar (3.0), baking soda solution (8.5), drain cleaner (13.0). Which has lowest H+ concentration?", "Drain cleaner", "Baking soda solution", "Milk", "Vinegar", "A", "Highest pH (13.0) corresponds to the lowest H+ ion concentration.", QuestionDifficulty.EASY),

        # --- RESERVE (11) ---
        ("RESERVE", "Identify onion olfactory test", "Strips of cloth treated with onion juice lose their odour when dipped in:", "Sodium hydroxide solution", "Dilute hydrochloric acid", "Vinegar", "Lemon juice", "A", "Onion is an olfactory indicator whose smell disappears in basic NaOH.", QuestionDifficulty.EASY),
        ("RESERVE", "Identify salt of strong acid + strong base", "Potassium nitrate (KNO3) aqueous solution has a pH of:", "7", "2", "11", "13", "A", "KNO3 derives from strong base KOH and strong acid HNO3 (neutral, pH 7).", QuestionDifficulty.MEDIUM),
        ("RESERVE", "Recognize sour taste acid in curd", "Which acid is formed when milk turns into curd?", "Lactic acid", "Tartaric acid", "Formic acid", "Nitric acid", "A", "Lactobacillus converts lactose into lactic acid.", QuestionDifficulty.EASY),
        ("RESERVE", "Recognize citric acid source", "Which naturally occurring substance is rich in citric acid?", "Lemon", "Vinegar", "Sour milk", "Ant sting", "A", "Citrus fruits like lemon and orange contain citric acid.", QuestionDifficulty.EASY),
        ("RESERVE", "Identify acid in vinegar", "Household vinegar is a dilute aqueous solution of:", "Acetic acid", "Oxalic acid", "Sulphuric acid", "Carbonic acid", "A", "Vinegar contains 5-8% acetic (ethanoic) acid.", QuestionDifficulty.EASY),
        ("RESERVE", "Explain bleaching powder disinfectant use", "Why is bleaching powder added to drinking water supplies?", "To disinfect and kill germs", "To increase water hardness", "To lower pH to 2", "To precipitate sodium chloride", "A", "Bleaching powder acts as an oxidizing disinfectant.", QuestionDifficulty.EASY),
        ("RESERVE", "Identify fire extinguisher salt", "Soda-acid fire extinguishers utilize sodium hydrogen carbonate and sulphuric acid to generate:", "Carbon dioxide", "Hydrogen", "Oxygen", "Methane", "A", "2NaHCO3 + H2SO4 -> Na2SO4 + 2H2O + 2CO2.", QuestionDifficulty.MEDIUM),
        ("RESERVE", "Compare metallic vs non-metallic oxide", "Which pair correctly pairs a basic oxide and an acidic oxide?", "MgO and SO2", "SO2 and CO2", "Na2O and CaO", "NO2 and P4O10", "A", "MgO is a basic metal oxide; SO2 is an acidic non-metal oxide.", QuestionDifficulty.MEDIUM),
        ("RESERVE", "Identify tomato natural acid", "Which organic acid is found in tomatoes?", "Oxalic acid", "Hydrochloric acid", "Methanoic acid", "Boric acid", "A", "Tomatoes naturally contain oxalic acid.", QuestionDifficulty.EASY),
        ("RESERVE", "Identify borax / glass industry salt", "Which sodium compound is extensively used in glass, soap, and paper industries?", "Washing soda", "Common salt", "Calcium oxychloride", "Plaster of Paris", "A", "Sodium carbonate (washing soda) is used in glass, soap, and paper manufacture.", QuestionDifficulty.EASY),
        ("RESERVE", "Contrast anhydrous vs hydrated salt", "Adding a few drops of water to white anhydrous copper sulphate restores:", "Blue colour", "Green precipitate", "Black ash", "Brick-red gas", "A", "Rehydration reforms blue CuSO4.5H2O crystals.", QuestionDifficulty.EASY),
    ]
    assert len(raw) == 66
    return [
        CandidateAuthoringSpec(
            round_slot=slot,
            learning_objective=lo,
            question_text=qt,
            option_a=oa,
            option_b=ob,
            option_c=oc,
            option_d=od,
            correct_option=corr,
            explanation=expl,
            difficulty=diff,
        )
        for slot, lo, qt, oa, ob, oc, od, corr, expl, diff in raw
    ]
