"""
Research Pilot Readiness & Representative Candidate Bank Service (Sprint 5 — Batch 5).

Establishes:
1. Honest inventory of active Standard 11-12 Science pilot topics against the target plan.
   (Legacy Grade 10 Science pilot topics are retired from active defaults and preserved
   only as LEGACY_GRADE10_PILOT_TOPICS for historical audit traceability.)
2. Representative pilot candidate-bank preparation (66 DRAFT items partitioned cleanly
   into disjoint R1/R2/R3/R4/R5/RESERVE slots) without fabricating reviewer approvals.
3. Assessment-form quality & disjointness audit (distinguishing author-estimated
   difficulty from empirically calibrated item difficulty).
4. Research participation & ML scientific training gate checks (NOT_READY when 0
   authorized real longitudinal observations exist).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import random
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy.orm import Session

from backend.app.domain.enums import OptionKey, QuestionDifficulty, QuestionStatus
from backend.app.models.assessment_models import MCQQuestion
from backend.app.models.curriculum_models import LearningContent, Topic
from backend.app.models.longitudinal_models import (
    LongitudinalCycle,
    ResearchApprovalRecord,
    ResearchPseudonym,
)
from backend.app.services.question_quality_service import QuestionQualityValidator


@dataclass(frozen=True)
class PilotTopicSpec:
    topic_id: str
    title: str
    chapter_title: str
    target_formal_per_round: int = 10
    target_r2_practice: int = 15
    target_reserve: int = 11

    @property
    def total_target(self) -> int:
        return (self.target_formal_per_round * 4) + self.target_r2_practice + self.target_reserve


# Retired Grade 10 pilot specifications retained ONLY for historical audit traceability.
LEGACY_GRADE10_PILOT_TOPICS: List[PilotTopicSpec] = [
    PilotTopicSpec("5a321a44-bc06-4db4-a50f-5e53f913b612", "Chemical Reactions and Equations", "Ch. 1"),
    PilotTopicSpec("efee2da2-bd20-42bb-ad01-df2516530b1f", "Acids, Bases and Salts", "Ch. 2"),
    PilotTopicSpec("0a40d615-e590-4088-bbb5-3ab26de1c1e4", "Metals and Non-metals", "Ch. 3"),
    PilotTopicSpec("9b029f78-a6e2-4776-93a1-0af927cfea40", "Carbon and its Compounds", "Ch. 4"),
    PilotTopicSpec("ea3cb4fd-f34d-409b-b0f6-d69b70db05b0", "Electricity", "Ch. 11"),
]

# Active pilot topics must be explicitly configured from Standard 11-12 Science (PR-03B.2B).
PILOT_TOPICS: List[PilotTopicSpec] = []

SLOT_QUOTAS = {
    "R1_DIAGNOSTIC": 10,
    "R2_GUIDED_PRACTICE": 15,
    "R3_IMMEDIATE": 10,
    "R4_DELAYED": 10,
    "R5_CONSOLIDATION": 10,
    "RESERVE": 11,
}


class ResearchPilotReadinessService:
    """Audits pilot question banks, prepares DRAFT candidate forms, and enforces ML readiness gates."""

    def __init__(self, db: Session):
        self.db = db

    def audit_pilot_question_bank(self, pilot_topics: Optional[List[PilotTopicSpec]] = None) -> Dict[str, Any]:
        topic_reports: List[Dict[str, Any]] = []
        total_target = 0
        total_formal_eligible = 0
        total_candidates = 0

        for spec in (pilot_topics if pilot_topics is not None else PILOT_TOPICS):
            total_target += spec.total_target
            qs = self.db.query(MCQQuestion).filter(MCQQuestion.topic_id == spec.topic_id).all()
            lc_count = self.db.query(LearningContent).filter(LearningContent.topic_id == spec.topic_id).count()

            approved_count = sum(
                1 for q in qs if q.status in (QuestionStatus.APPROVED, QuestionStatus.PUBLISHED)
            )
            formal_eligible = sum(
                1
                for q in qs
                if q.status in (QuestionStatus.APPROVED, QuestionStatus.PUBLISHED)
                and bool(q.formal_assessment_eligible)
                and bool(q.reviewer_id)
                and bool(q.language and q.language.strip())
            )
            draft_count = sum(1 for q in qs if q.status == QuestionStatus.DRAFT)
            shortfall = max(0, spec.total_target - formal_eligible)

            total_candidates += len(qs)
            total_formal_eligible += formal_eligible

            topic_reports.append(
                {
                    "topic_id": spec.topic_id,
                    "title": spec.title,
                    "chapter": spec.chapter_title,
                    "target_total": spec.total_target,
                    "existing_candidates": len(qs),
                    "draft_candidates": draft_count,
                    "approved_or_published": approved_count,
                    "formal_assessment_eligible": formal_eligible,
                    "learning_content_sources": lc_count,
                    "shortfall": shortfall,
                    "academic_review_status": "READY" if shortfall == 0 else "NEEDS_ACADEMIC_REVIEW",
                }
            )

        return {
            "total_target_items": total_target,
            "total_existing_candidates": total_candidates,
            "total_formal_eligible": total_formal_eligible,
            "total_shortfall": max(0, total_target - total_formal_eligible),
            "pilot_question_bank_status": "READY" if (total_target > 0 and total_formal_eligible >= total_target) else "NOT_READY",
            "topics": topic_reports,
        }

    def prepare_representative_pilot_candidate_bank(
        self,
        *,
        topic_id: str,
        source_content_id: str,
        language: str = "en",
    ) -> Dict[str, Any]:
        """
        Stage 66 substantively distinct, source-grounded DRAFT candidates partitioned across
        R1 (10), R2 (15), R3 (10), R4 (10), R5 (10), and RESERVE (11) without fabricating
        human reviewer approvals (formal_assessment_eligible=False).
        """
        topic = self.db.query(Topic).filter(Topic.id == topic_id).first()
        if not topic:
            raise ValueError(f"Topic '{topic_id}' not found.")
        lc = self.db.query(LearningContent).filter(LearningContent.id == source_content_id).first()
        if not lc:
            raise ValueError(f"LearningContent '{source_content_id}' not found.")

        # 66 distinct chemistry scenarios covering 8 core concepts of Chemical Reactions and Equations
        scenarios = [
            # Concept 1: Balancing & Conservation of Mass
            ("Balance: a Fe + b H2O -> Fe3O4 + c H2. What are (a, b, c)?", "(3, 4, 4)", "(2, 3, 3)", "(3, 2, 2)", "(1, 4, 4)", "A", "Conservation of Fe, H, and O atoms gives 3 Fe + 4 H2O -> Fe3O4 + 4 H2.", "Balancing Equations", "EASY"),
            ("In 2 Mg + O2 -> 2 MgO, if 48 g of Mg reacts completely with O2, what mass of MgO forms? (Mg=24, O=16)", "80 g", "40 g", "64 g", "96 g", "A", "2 mol Mg (48 g) yields 2 mol MgO (2 x 40 g = 80 g).", "Conservation of Mass", "MEDIUM"),
            ("Which coefficient of O2 balances C3H8 + x O2 -> 3 CO2 + 4 H2O?", "5", "4", "6", "3", "A", "Right side has 3x2 + 4 = 10 O atoms, requiring 5 O2.", "Balancing Equations", "EASY"),
            ("Why must a skeletal chemical equation be balanced?", "To satisfy the law of conservation of mass", "To increase reaction temperature", "To change reactant state", "To double product yield", "A", "Atoms are neither created nor destroyed in a chemical reaction.", "Conservation of Mass", "EASY"),
            ("Balance: p Al + q HCl -> r AlCl3 + s H2. What is p + q?", "8", "6", "5", "10", "A", "2 Al + 6 HCl -> 2 AlCl3 + 3 H2, so p + q = 2 + 6 = 8.", "Balancing Equations", "MEDIUM"),
            ("In N2 + 3 H2 -> 2 NH3, how many moles of H2 are needed for 4 moles of NH3?", "6 mol", "3 mol", "4 mol", "2 mol", "A", "3 mol H2 produces 2 mol NH3, so 4 mol NH3 requires 6 mol H2.", "Stoichiometry", "EASY"),
            ("Which physical state symbol denotes an aqueous solution in a balanced equation?", "(aq)", "(l)", "(s)", "(g)", "A", "(aq) denotes a substance dissolved in water.", "Chemical Equations", "EASY"),
            ("Balance: Pb(NO3)2 -> x PbO + y NO2 + O2. What are (x, y)?", "(2, 4)", "(1, 2)", "(2, 2)", "(4, 2)", "A", "2 Pb(NO3)2 -> 2 PbO + 4 NO2 + O2.", "Balancing Equations", "MEDIUM"),
            ("Which law states total mass of products equals total mass of reactants?", "Law of conservation of mass", "Law of definite volume", "Avogadro's law", "Graham's law", "A", "Mass is conserved across chemical transformations.", "Conservation of Mass", "EASY"),
            ("In 2 KClO3 -> 2 KCl + 3 O2, how many O2 molecules form from 4 formula units of KClO3?", "6", "3", "4", "2", "A", "Doubling the equation gives 4 KClO3 -> 4 KCl + 6 O2.", "Stoichiometry", "MEDIUM"),
            # Concept 2: Combination Reactions
            ("CaO(s) + H2O(l) -> Ca(OH)2(aq) + heat is an example of:", "Exothermic combination reaction", "Endothermic decomposition", "Double displacement", "Photochemical reduction", "A", "Quicklime combines with water releasing heat to form slaked lime.", "Combination Reactions", "EASY"),
            ("Which substance is formed when quicklime reacts vigorously with water?", "Calcium hydroxide (slaked lime)", "Calcium carbonate", "Calcium chloride", "Calcium sulfate", "A", "CaO + H2O -> Ca(OH)2 (slaked lime).", "Combination Reactions", "EASY"),
            ("Why do walls whitewashed with Ca(OH)2 turn shiny after 2–3 days?", "Ca(OH)2 reacts with atmospheric CO2 to form CaCO3", "Water evaporates leaving CaO", "Ca(OH)2 melts in sunlight", "O2 oxidizes Ca(OH)2 to CaO2", "A", "Ca(OH)2 + CO2 -> CaCO3 + H2O forms a shiny carbonate layer.", "Combination Reactions", "MEDIUM"),
            ("Burning of coal: C(s) + O2(g) -> CO2(g) is classified as:", "Combination reaction", "Decomposition reaction", "Displacement reaction", "Precipitation reaction", "A", "Two reactants combine to form a single product CO2.", "Combination Reactions", "EASY"),
            ("Formation of water from H2(g) and O2(g) is a:", "Combination reaction", "Double displacement", "Thermal decomposition", "Neutralization", "A", "2 H2 + O2 -> 2 H2O forms one compound from two elements.", "Combination Reactions", "EASY"),
            ("When magnesium ribbon burns in air with a dazzling white flame, the white ash formed is:", "Magnesium oxide (MgO)", "Magnesium nitride only", "Magnesium carbonate", "Magnesium hydroxide", "A", "2 Mg + O2 -> 2 MgO.", "Combination Reactions", "EASY"),
            ("Why is magnesium ribbon cleaned with sandpaper before burning?", "To remove the protective magnesium oxide/carbonate layer", "To increase its mass", "To coat it with silica", "To cool the ribbon", "A", "Surface oxide layer slows ignition; rubbing exposes fresh Mg.", "Combination Reactions", "EASY"),
            ("Reaction of NH3(g) + HCl(g) -> NH4Cl(s) represents:", "Combination of two compounds", "Thermal decomposition", "Redox displacement", "Electrolytic decomposition", "A", "Two compounds combine to yield a single solid salt.", "Combination Reactions", "MEDIUM"),
            # Concept 3: Decomposition Reactions
            ("Heating ferrous sulfate crystals (FeSO4·7H2O) first loses water and then decomposes to:", "Fe2O3, SO2, and SO3", "FeO and H2S", "Fe3O4 and SO2 only", "Fe and H2SO4", "A", "2 FeSO4(s) -> Fe2O3(s) + SO2(g) + SO3(g).", "Decomposition Reactions", "MEDIUM"),
            ("Brown fumes evolved on heating lead nitrate Pb(NO3)2 are due to:", "Nitrogen dioxide (NO2)", "Oxygen (O2)", "Nitric oxide (NO)", "Lead oxide vapor", "A", "2 Pb(NO3)2 -> 2 PbO + 4 NO2 (brown fumes) + O2.", "Decomposition Reactions", "EASY"),
            ("During electrolysis of acidified water, the gas volume ratio H2 : O2 collected is:", "2 : 1", "1 : 2", "1 : 1", "3 : 1", "A", "2 H2O -> 2 H2 + O2 yields twice the volume of H2 as O2.", "Electrolytic Decomposition", "EASY"),
            ("Why does white silver chloride turn grey in sunlight?", "Photolytic decomposition to metallic Ag and Cl2", "Oxidation to Ag2O", "Absorption of moisture", "Reaction with nitrogen", "A", "2 AgCl(s) --sunlight--> 2 Ag(s) + Cl2(g).", "Photolytic Decomposition", "EASY"),
            ("Which compound is used in black-and-white photography due to light sensitivity?", "Silver bromide (AgBr)", "Sodium chloride (NaCl)", "Barium sulfate (BaSO4)", "Calcium oxide (CaO)", "A", "2 AgBr --sunlight--> 2 Ag + Br2.", "Photolytic Decomposition", "EASY"),
            ("Thermal decomposition of limestone CaCO3(s) produces:", "CaO(s) and CO2(g)", "Ca(OH)2 and CO", "CaC2 and O2", "Ca and CO3", "A", "CaCO3(s) --heat--> CaO(s) + CO2(g).", "Thermal Decomposition", "EASY"),
            ("Why are decomposition reactions generally opposite to combination reactions?", "A single reactant breaks into two or more simpler substances", "Two products merge into one", "Heat is always released", "Ions only exchange partners", "A", "Decomposition splits one compound whereas combination merges reactants.", "Decomposition Reactions", "EASY"),
            ("In electrolysis of water, which gas collects at the cathode?", "Hydrogen (H2)", "Oxygen (O2)", "Chlorine (Cl2)", "Nitrogen (N2)", "A", "H+ ions gain electrons at the cathode to form H2(g).", "Electrolytic Decomposition", "MEDIUM"),
            # Concept 4: Single Displacement
            ("When an iron nail is dipped in blue CuSO4 solution, the solution turns:", "Pale green due to FeSO4 formation", "Deep red due to Fe2O3", "Colorless due to H2SO4", "Bright yellow due to Cu", "A", "Fe + CuSO4 -> FeSO4 (pale green) + Cu (brown deposit).", "Displacement Reactions", "EASY"),
            ("Why can zinc displace copper from CuSO4(aq) but silver cannot?", "Zinc is more reactive than copper, whereas silver is less reactive", "Zinc is denser than silver", "Copper is more reactive than zinc", "Silver is a liquid metal", "A", "Reactivity order: Zn > Fe > Cu > Ag.", "Displacement Reactions", "EASY"),
            ("In Pb(s) + CuCl2(aq) -> PbCl2(aq) + Cu(s), which species is displaced?", "Copper (Cu)", "Lead (Pb)", "Chlorine (Cl)", "Water", "A", "More reactive Pb displaces Cu from CuCl2.", "Displacement Reactions", "EASY"),
            ("Which metal does NOT displace H2 from dilute HCl?", "Copper (Cu)", "Zinc (Zn)", "Magnesium (Mg)", "Iron (Fe)", "A", "Cu lies below hydrogen in the reactivity series.", "Displacement Reactions", "MEDIUM"),
            ("Brownish deposit formed on an iron nail immersed in CuSO4(aq) is:", "Metallic copper (Cu)", "Iron(III) oxide", "Copper(II) oxide", "Ferrous sulfide", "A", "Cu2+ is reduced to solid Cu on the nail surface.", "Displacement Reactions", "EASY"),
            ("In Zn + H2SO4 -> ZnSO4 + H2, this reaction is both:", "Displacement and redox reaction", "Combination and endothermic", "Double displacement and precipitation", "Photolytic decomposition", "A", "Zn displaces H2 while Zn is oxidized and H+ is reduced.", "Displacement Reactions", "MEDIUM"),
            ("Which reaction will NOT occur spontaneously?", "Cu(s) + FeSO4(aq)", "Fe(s) + CuSO4(aq)", "Zn(s) + CuSO4(aq)", "Mg(s) + ZnSO4(aq)", "A", "Cu is less reactive than Fe and cannot displace Fe2+.", "Displacement Reactions", "MEDIUM"),
            ("When granulated zinc reacts with dilute H2SO4, the gas evolved burns with a:", "Pop sound (Hydrogen)", "Blue flame (CO)", "Relighted splint (O2)", "Pungent odor (SO2)", "A", "Hydrogen gas burns with a characteristic pop sound.", "Displacement Reactions", "EASY"),
            # Concept 5: Double Displacement & Precipitation
            ("Mixing Na2SO4(aq) and BaCl2(aq) produces a white precipitate of:", "Barium sulfate (BaSO4)", "Sodium chloride (NaCl)", "Barium sulfide (BaS)", "Sodium sulfate", "A", "Na2SO4 + BaCl2 -> BaSO4(s) + 2 NaCl(aq).", "Double Displacement", "EASY"),
            ("Why is Na2SO4 + BaCl2 -> BaSO4 + 2 NaCl called a double displacement reaction?", "Ions are exchanged between the two reacting compounds", "Oxygen is added to sodium", "Heat decomposes barium", "A single element displaces two metals", "A", "Ba2+ and Na+ exchange SO4^2- and Cl- anions.", "Double Displacement", "EASY"),
            ("Mixing Pb(NO3)2(aq) and KI(aq) yields a yellow precipitate of:", "Lead(II) iodide (PbI2)", "Potassium nitrate (KNO3)", "Lead(II) oxide (PbO)", "Iodine (I2)", "A", "Pb(NO3)2 + 2 KI -> PbI2(s, yellow) + 2 KNO3(aq).", "Precipitation Reactions", "EASY"),
            ("Any reaction that produces an insoluble solid separating from solution is a:", "Precipitation reaction", "Sublimation", "Photolysis", "Combustion", "A", "The insoluble solid formed is a precipitate.", "Precipitation Reactions", "EASY"),
            ("In AgNO3(aq) + NaCl(aq) -> AgCl(s) + NaNO3(aq), the white precipitate is:", "Silver chloride (AgCl)", "Sodium nitrate (NaNO3)", "Silver oxide (Ag2O)", "Sodium chloride", "A", "Ag+ combines with Cl- to form insoluble white AgCl.", "Double Displacement", "EASY"),
            ("Neutralization HCl(aq) + NaOH(aq) -> NaCl(aq) + H2O(l) is a type of:", "Double displacement reaction", "Decomposition reaction", "Combination reaction", "Photochemical reaction", "A", "H+ and Na+ exchange Cl- and OH- ions.", "Double Displacement", "MEDIUM"),
            ("Which spectator ions remain in solution during BaCl2(aq) + Na2SO4(aq)?", "Na+ and Cl-", "Ba2+ and SO4^2-", "H+ and OH-", "Ba2+ and Cl-", "A", "NaCl remains dissolved as Na+ and Cl- ions.", "Double Displacement", "HARD"),
            ("What color precipitate forms when CuSO4(aq) reacts with H2S(g)?", "Black (CuS)", "White (CuSO4)", "Yellow (CuI)", "Green (CuCO3)", "A", "CuSO4 + H2S -> CuS(s, black) + H2SO4.", "Precipitation Reactions", "HARD"),
            # Concept 6: Oxidation & Reduction (Redox)
            ("When copper powder is heated in air, its surface turns black due to:", "Oxidation of Cu to CuO", "Reduction of Cu to Cu2O", "Deposition of soot", "Formation of CuSO4", "A", "2 Cu + O2 --heat--> 2 CuO (black).", "Oxidation", "EASY"),
            ("Passing H2 gas over heated black CuO turns it brown again because:", "CuO is reduced to metallic Cu and H2 is oxidized to H2O", "CuO decomposes to Cu and O3", "H2 dissolves CuO", "CuO forms Cu(OH)2", "A", "CuO + H2 -> Cu + H2O.", "Redox Reactions", "EASY"),
            ("In ZnO + C -> Zn + CO, which substance is oxidized?", "Carbon (C)", "Zinc oxide (ZnO)", "Zinc (Zn)", "None", "A", "C gains oxygen to form CO, so C is oxidized.", "Redox Reactions", "EASY"),
            ("In MnO2 + 4 HCl -> MnCl2 + 2 H2O + Cl2, which substance is reduced?", "MnO2", "HCl", "Cl2", "H2O", "A", "MnO2 loses oxygen (Mn4+ -> Mn2+), so MnO2 is reduced.", "Redox Reactions", "MEDIUM"),
            ("In 2 PbO + C -> 2 Pb + CO2, which statement is correct?", "PbO is reduced and C is oxidized", "PbO is oxidized and C is reduced", "Both PbO and C are reduced", "Neither is oxidized", "A", "PbO loses oxygen (reduced) while C gains oxygen (oxidized).", "Redox Reactions", "EASY"),
            ("In 4 Na(s) + O2(g) -> 2 Na2O(s), the oxidizing agent is:", "O2", "Na", "Na2O", "None", "A", "O2 oxidizes Na to Na+ while itself being reduced.", "Redox Reactions", "MEDIUM"),
            ("In Fe2O3 + 2 Al -> 2 Fe + Al2O3, which species acts as the reducing agent?", "Aluminum (Al)", "Iron(III) oxide (Fe2O3)", "Iron (Fe)", "Aluminum oxide", "A", "Al reduces Fe2O3 to Fe by accepting oxygen.", "Redox Reactions", "MEDIUM"),
            ("Oxidation in classical terms is defined as:", "Gain of oxygen or loss of hydrogen", "Loss of oxygen or gain of hydrogen", "Gain of electrons only", "Decrease in oxidation state", "A", "Classical oxidation involves O gain or H loss.", "Oxidation", "EASY"),
            # Concept 7: Exothermic & Endothermic
            ("Respiration C6H12O6(aq) + 6 O2(aq) -> 6 CO2 + 6 H2O + energy is:", "An exothermic process", "An endothermic process", "A photolytic reaction", "A precipitation reaction", "A", "Glucose oxidation releases energy for cellular work.", "Exothermic Processes", "EASY"),
            ("Decomposition of vegetable matter into compost is an example of:", "Exothermic reaction", "Endothermic reaction", "Electrolytic decomposition", "Neutralization", "A", "Microbial breakdown releases heat.", "Exothermic Processes", "EASY"),
            ("Why is photosynthesis considered an endothermic process?", "It absorbs sunlight energy to convert CO2 and H2O into glucose", "It releases heat at night", "It burns oxygen", "It forms a precipitate", "A", "Energy input from sunlight is required.", "Endothermic Processes", "EASY"),
            ("When Ba(OH)2 reacts with NH4Cl in a test tube, the tube feels cold because the reaction is:", "Endothermic", "Exothermic", "Combustion", "Combination", "A", "It absorbs thermal energy from the surroundings.", "Endothermic Processes", "MEDIUM"),
            ("Burning of natural gas: CH4(g) + 2 O2(g) -> CO2(g) + 2 H2O(g) is:", "Exothermic", "Endothermic", "Photochemical", "Double displacement", "A", "Combustion of methane releases substantial heat.", "Exothermic Processes", "EASY"),
            ("Which reaction absorbs energy to proceed?", "2 AgCl(s) -> 2 Ag(s) + Cl2(g) in sunlight", "CaO + H2O -> Ca(OH)2", "CH4 + 2 O2 -> CO2 + 2 H2O", "Zn + H2SO4 -> ZnSO4 + H2", "A", "Photolytic decomposition requires light energy.", "Endothermic Processes", "MEDIUM"),
            ("Dissolution of quicklime in water causes the beaker temperature to:", "Increase", "Decrease", "Remain strictly constant", "Drop below 0 C", "A", "Slaking of lime is strongly exothermic.", "Exothermic Processes", "EASY"),
            ("Thermal decomposition of CaCO3 requires continuous heating, making it:", "Endothermic", "Exothermic", "Spontaneous at room temperature", "Neutralization", "A", "Heat is absorbed to break carbonate bonds.", "Endothermic Processes", "EASY"),
            # Concept 8: Corrosion & Rancidity
            ("The black coating developed on silver articles exposed to air is:", "Silver sulfide (Ag2S)", "Silver oxide (Ag2O)", "Silver chloride (AgCl)", "Silver carbonate", "A", "Silver reacts with trace H2S in air to form black Ag2S.", "Corrosion", "EASY"),
            ("The green coating formed on copper vessels in moist air is:", "Basic copper carbonate", "Copper(II) sulfide", "Copper(I) oxide", "Copper(II) sulfate", "A", "Cu reacts with moist CO2 and O2 to form green CuCO3·Cu(OH)2.", "Corrosion", "MEDIUM"),
            ("Why are potato-chip bags flushed with nitrogen gas?", "To prevent oxidation (rancidity) of fats and oils", "To add crispness by freezing", "To react with starch", "To increase bag mass", "A", "Inert nitrogen displaces oxygen, preventing lipid oxidation.", "Rancidity", "EASY"),
            ("What is rancidity?", "Slow oxidation of fats and oils causing foul smell and taste", "Rusting of iron pipes", "Evaporation of water", "Fermentation of sugar", "A", "Oxidation of oils/fats alters odor and flavor.", "Rancidity", "EASY"),
            ("Which method helps prevent iron rusting?", "Galvanization, painting, or oiling", "Immersing in saltwater", "Exposing to moist SO2", "Rubbing with sandpaper daily", "A", "Barrier coatings or sacrificial zinc prevent O2/H2O contact.", "Corrosion", "EASY"),
            ("Substances added to fatty foods to slow down oxidation are called:", "Antioxidants", "Oxidizing agents", "Catalysts", "Indicators", "A", "Antioxidants inhibit free-radical lipid oxidation.", "Rancidity", "EASY"),
            ("Rusting of iron requires the simultaneous presence of:", "Oxygen and moisture (water)", "Nitrogen and carbon dioxide", "Dry argon only", "Sunlight and silica", "A", "Both O2 and H2O are required for rust (Fe2O3·xH2O) formation.", "Corrosion", "EASY"),
            ("Storing food in airtight containers slows rancidity primarily by:", "Limiting exposure to atmospheric oxygen", "Lowering gravitational pressure", "Increasing light intensity", "Adding moisture", "A", "Reduced oxygen contact slows fat oxidation.", "Rancidity", "EASY"),
        ]

        assert len(scenarios) == 66
        slot_order = [
            ("R1_DIAGNOSTIC", 10),
            ("R2_GUIDED_PRACTICE", 15),
            ("R3_IMMEDIATE", 10),
            ("R4_DELAYED", 10),
            ("R5_CONSOLIDATION", 10),
            ("RESERVE", 11),
        ]

        created_by_slot: Dict[str, List[str]] = {}
        skipped_existing = 0
        opt_keys = [OptionKey.A, OptionKey.B, OptionKey.C, OptionKey.D]
        sc_idx = 0

        for slot_name, quota in slot_order:
            created_by_slot[slot_name] = []
            for item_num in range(1, quota + 1):
                stem, a_txt, b_txt, c_txt, d_txt, _orig_corr, expl, concept_name, diff_str = scenarios[sc_idx]
                sc_idx += 1

                # Rotate correct option deterministically across A/B/C/D so answers aren't biased to A
                rot = (sc_idx - 1) % 4
                opts_raw = [a_txt, b_txt, c_txt, d_txt]
                rotated = opts_raw[-rot:] + opts_raw[:-rot] if rot else opts_raw
                corr_enum = opt_keys[rot]

                existing = (
                    self.db.query(MCQQuestion)
                    .filter(MCQQuestion.topic_id == topic_id, MCQQuestion.question_text == stem)
                    .first()
                )
                if existing:
                    created_by_slot[slot_name].append(existing.id)
                    skipped_existing += 1
                    continue

                gen_ver = f"pilot-bank-v2.0:{slot_name}:item-{item_num}"
                val = QuestionQualityValidator.validate_candidate(
                    self.db,
                    topic_id=topic_id,
                    question_text=stem,
                    option_a=rotated[0],
                    option_b=rotated[1],
                    option_c=rotated[2],
                    option_d=rotated[3],
                    correct_option=corr_enum.value,
                    explanation=expl,
                    source_content_id=source_content_id,
                    language=language,
                    generation_version=gen_ver,
                )
                if not val.is_structurally_valid:
                    raise ValueError(f"Candidate validation failed for {slot_name} #{item_num}: {val.errors}")

                qid = str(uuid.uuid4())
                self.db.add(
                    MCQQuestion(
                        id=qid,
                        topic_id=topic_id,
                        source_content_id=source_content_id,
                        question_text=stem,
                        option_a=rotated[0],
                        option_b=rotated[1],
                        option_c=rotated[2],
                        option_d=rotated[3],
                        correct_option=corr_enum,
                        explanation=expl,
                        difficulty=QuestionDifficulty(diff_str),
                        status=QuestionStatus.DRAFT,
                        language=language,
                        learning_objective=f"{topic.title} — {concept_name} ({slot_name})",
                        generation_version=gen_ver,
                        formal_assessment_eligible=False,
                        reviewer_id=None,
                        reviewed_at=None,
                    )
                )
                created_by_slot[slot_name].append(qid)

        self.db.commit()
        return {
            "topic_id": topic_id,
            "source_content_id": source_content_id,
            "total_staged_drafts": sum(len(v) for v in created_by_slot.values()),
            "skipped_existing": skipped_existing,
            "slot_counts": {k: len(v) for k, v in created_by_slot.items()},
            "slots": created_by_slot,
            "formal_assessment_eligible": False,
            "status_enforced": QuestionStatus.DRAFT.value,
        }

    def audit_assessment_form_quality(self, *, topic_id: str) -> Dict[str, Any]:
        """Verify disjointness, source traceability, and difficulty-label honesty for a topic bank."""
        rows = self.db.query(MCQQuestion).filter(MCQQuestion.topic_id == topic_id).all()
        stems = [r.question_text.strip().lower() for r in rows]
        unique_stems = len(set(stems))
        slot_sets: Dict[str, set[str]] = {k: set() for k in SLOT_QUOTAS}
        missing_source = 0
        missing_language = 0
        formal_eligible = 0
        diff_dist: Dict[str, int] = {}

        for r in rows:
            if not r.source_content_id:
                missing_source += 1
            if not (r.language and r.language.strip()):
                missing_language += 1
            if r.formal_assessment_eligible and r.reviewer_id and r.status in (QuestionStatus.APPROVED, QuestionStatus.PUBLISHED):
                formal_eligible += 1
            d_key = r.difficulty.value if hasattr(r.difficulty, "value") else str(r.difficulty)
            diff_dist[d_key] = diff_dist.get(d_key, 0) + 1
            gv = r.generation_version or ""
            for slot in SLOT_QUOTAS:
                if f":{slot}:" in gv:
                    slot_sets[slot].add(r.id)

        # Check disjointness between formal rounds and R2 practice
        formal_union = slot_sets["R1_DIAGNOSTIC"] | slot_sets["R3_IMMEDIATE"] | slot_sets["R4_DELAYED"] | slot_sets["R5_CONSOLIDATION"]
        r2_overlap = len(formal_union & slot_sets["R2_GUIDED_PRACTICE"])

        return {
            "topic_id": topic_id,
            "total_questions": len(rows),
            "unique_stems": unique_stems,
            "duplicate_stems": len(rows) - unique_stems,
            "near_duplicate_stem_pairs": self._find_near_duplicate_stems(rows),
            "r2_practice_overlap_with_formal": r2_overlap,
            "missing_source_provenance": missing_source,
            "missing_language": missing_language,
            "formal_assessment_eligible": formal_eligible,
            "answer_position_distribution": self._answer_distribution(rows),
            "answer_key_bias_detected": self._has_answer_key_bias(rows),
            "round_difficulty_breakdown": self._round_difficulty_breakdown(rows),
            "author_estimated_difficulty_distribution": diff_dist,
            "difficulty_calibration_status": "AUTHOR_ESTIMATED_NOT_EMPIRICALLY_CALIBRATED",
            "form_equivalence_status": "UNESTABLISHED_PROVISIONAL_BLUEPRINT",
        }

    @staticmethod
    def _answer_distribution(rows: List[MCQQuestion]) -> Dict[str, int]:
        dist = {"A": 0, "B": 0, "C": 0, "D": 0}
        for r in rows:
            k = r.correct_option.value if hasattr(r.correct_option, "value") else str(r.correct_option)
            if k in dist:
                dist[k] += 1
        return dist

    @classmethod
    def _has_answer_key_bias(cls, rows: List[MCQQuestion]) -> bool:
        if len(rows) < 8:
            return False
        dist = cls._answer_distribution(rows)
        return max(dist.values()) / len(rows) > 0.45

    @staticmethod
    def _round_difficulty_breakdown(rows: List[MCQQuestion]) -> Dict[str, Dict[str, int]]:
        out: Dict[str, Dict[str, int]] = {k: {} for k in SLOT_QUOTAS}
        for r in rows:
            gv = r.generation_version or ""
            d_key = r.difficulty.value if hasattr(r.difficulty, "value") else str(r.difficulty)
            for slot in SLOT_QUOTAS:
                if f":{slot}:" in gv:
                    out[slot][d_key] = out[slot].get(d_key, 0) + 1
                    break
        return out

    @staticmethod
    def _find_near_duplicate_stems(rows: List[MCQQuestion], threshold: float = 0.75) -> List[Dict[str, Any]]:
        token_sets = []
        for r in rows:
            toks = {w for w in r.question_text.lower().replace("?", " ").replace(",", " ").split() if len(w) > 2}
            token_sets.append((r.id, r.question_text[:80], toks))
        pairs: List[Dict[str, Any]] = []
        for i in range(len(token_sets)):
            id1, s1, t1 = token_sets[i]
            if not t1:
                continue
            for j in range(i + 1, len(token_sets)):
                id2, s2, t2 = token_sets[j]
                if not t2:
                    continue
                inter = len(t1 & t2)
                union = len(t1 | t2)
                if union > 0 and (inter / union) >= threshold:
                    pairs.append({"q1": id1, "q2": id2, "jaccard": round(inter / union, 3), "preview": s1})
        return pairs

    @staticmethod
    def invalidate_review_metadata(q: MCQQuestion) -> bool:
        """Invalidate prior academic review metadata whenever item text/options change."""
        had_review = bool(
            q.reviewer_id is not None
            or q.reviewed_at is not None
            or q.formal_assessment_eligible
            or q.status != QuestionStatus.DRAFT
        )
        q.status = QuestionStatus.DRAFT
        q.formal_assessment_eligible = False
        q.reviewer_id = None
        q.reviewed_at = None
        return had_review

    @classmethod
    def shuffle_question_options(cls, q: MCQQuestion, *, seed: str = "sprint8b-balance-v1") -> Dict[str, Any]:
        """Deterministically permute options A-D and remap correct_option, preserving semantics."""
        keys = ["A", "B", "C", "D"]
        opts = [q.option_a, q.option_b, q.option_c, q.option_d]
        orig_key = q.correct_option.value if hasattr(q.correct_option, "value") else str(q.correct_option)
        orig_idx = keys.index(orig_key)
        correct_text = opts[orig_idx]

        digest = hashlib.sha256(f"{seed}:{q.id}:{q.question_text}".encode("utf-8")).digest()
        rng = random.Random(int.from_bytes(digest[:8], "big"))
        perm = [0, 1, 2, 3]
        rng.shuffle(perm)
        new_opts = [opts[i] for i in perm]
        new_idx = new_opts.index(correct_text)
        new_key = keys[new_idx]

        changed = (new_opts != opts) or (new_key != orig_key)
        invalidated = False
        if changed:
            q.option_a, q.option_b, q.option_c, q.option_d = new_opts
            q.correct_option = OptionKey(new_key)
            invalidated = cls.invalidate_review_metadata(q)
        return {"changed": changed, "invalidated_review": invalidated, "old_key": orig_key, "new_key": new_key}

    def rebalance_pilot_options(self, *, topic_id: Optional[str] = None, seed: str = "sprint8b-balance-v1") -> Dict[str, Any]:
        """Correct answer-key position bias in pilot-bank-* drafts reproducibly with balanced A/B/C/D targets."""
        qry = self.db.query(MCQQuestion).filter(MCQQuestion.generation_version.like("pilot-bank-%"))
        if topic_id:
            qry = qry.filter(MCQQuestion.topic_id == topic_id)
        rows = qry.order_by(MCQQuestion.id.asc()).all()
        before_dist = self._answer_distribution(rows)
        keys = ["A", "B", "C", "D"]
        rebalanced = 0
        invalidated = 0
        for idx, q in enumerate(rows):
            opts = [q.option_a, q.option_b, q.option_c, q.option_d]
            orig_key = q.correct_option.value if hasattr(q.correct_option, "value") else str(q.correct_option)
            orig_idx = keys.index(orig_key)
            correct_text = opts[orig_idx]
            distractors = [opts[i] for i in range(4) if i != orig_idx]

            digest = hashlib.sha256(f"{seed}:{q.id}:{q.question_text}".encode("utf-8")).digest()
            rng = random.Random(int.from_bytes(digest[:8], "big"))
            rng.shuffle(distractors)

            target_idx = idx % 4
            new_opts = [""] * 4
            new_opts[target_idx] = correct_text
            d_pos = 0
            for slot in range(4):
                if slot != target_idx:
                    new_opts[slot] = distractors[d_pos]
                    d_pos += 1
            new_key = keys[target_idx]

            if (new_opts != opts) or (new_key != orig_key):
                q.option_a, q.option_b, q.option_c, q.option_d = new_opts
                q.correct_option = OptionKey(new_key)
                rebalanced += 1
                if self.invalidate_review_metadata(q):
                    invalidated += 1
        self.db.commit()
        after_dist = self._answer_distribution(rows)
        return {
            "total_processed": len(rows),
            "rebalanced_count": rebalanced,
            "invalidated_reviews": invalidated,
            "before_distribution": before_dist,
            "after_distribution": after_dist,
            "seed": seed,
        }

    def get_pilot_topic_blueprints(self, pilot_topics: Optional[List[PilotTopicSpec]] = None) -> Dict[str, Any]:
        """Return structured authoring blueprints across active Standard 11-12 Science pilot topics."""
        blueprints: List[Dict[str, Any]] = []
        for spec in (pilot_topics if pilot_topics is not None else PILOT_TOPICS):
            lc_cnt = self.db.query(LearningContent).filter(LearningContent.topic_id == spec.topic_id).count()
            existing_qs = self.db.query(MCQQuestion).filter(MCQQuestion.topic_id == spec.topic_id).all()
            formal_cnt = sum(
                1 for q in existing_qs
                if q.status in (QuestionStatus.APPROVED, QuestionStatus.PUBLISHED)
                and bool(q.formal_assessment_eligible)
                and bool(q.reviewer_id)
            )
            blueprints.append({
                "topic_id": spec.topic_id,
                "title": spec.title,
                "chapter": spec.chapter_title,
                "learning_content_sources": lc_cnt,
                "existing_candidates": len(existing_qs),
                "formal_eligible": formal_cnt,
                "total_target": spec.total_target,
                "slot_quotas": dict(SLOT_QUOTAS),
                "authoring_status": "CANDIDATES_STAGED_AWAITING_REVIEW" if len(existing_qs) >= spec.total_target else "BLUEPRINT_READY_FOR_AUTHORING",
            })
        return {"total_planned_items": sum(b["total_target"] for b in blueprints), "topics": blueprints}

    def get_pilot_readiness_report(self) -> Dict[str, Any]:
        bank = self.audit_pilot_question_bank()
        cycles = self.db.query(LongitudinalCycle).count()
        verified_consents = (
            self.db.query(ResearchPseudonym)
            .filter(
                ResearchPseudonym.consent_status == "CONSENTED",
                ResearchPseudonym.guardian_authorization_status == "VERIFIED",
                ResearchPseudonym.institutional_approval_ref.isnot(None),
            )
            .count()
        )
        pseudonyms = self.db.query(ResearchPseudonym).count()
        now_utc = datetime.now(timezone.utc)
        verified_approvals = (
            self.db.query(ResearchApprovalRecord)
            .filter(
                ResearchApprovalRecord.verification_status == "VERIFIED",
                ResearchApprovalRecord.verified_by_user_id.isnot(None),
                ResearchApprovalRecord.valid_until > now_utc,
            )
            .count()
        )
        r3_anchors = (
            self.db.query(LongitudinalCycle)
            .filter(LongitudinalCycle.r3_prediction_cutoff_at.isnot(None))
            .count()
        )

        ml_ready = False  # Requires ScientificTrainingGate with real, authorized, statistically powered observations
        return {
            "pilot_question_bank": bank,
            "research_participation": {
                "total_longitudinal_cycles": cycles,
                "verified_consented_cycles": verified_consents,
                "pseudonym_mappings": pseudonyms,
                "verified_research_approvals": verified_approvals,
                "institutional_approval_obtained": verified_approvals > 0,
                "ordinary_learning_independent_of_consent": True,
                "status": "READY_FOR_PILOT" if verified_approvals > 0 else "CONTROLS_IMPLEMENTED_AWAITING_IRB",
            },
            "ml_scientific_training_gate": {
                "longitudinal_cycles": cycles,
                "r3_prediction_anchors": r3_anchors,
                "authorized_observations": 0,
                "synthetic_models_blocked_from_production": True,
                "scientific_model_training": "READY" if ml_ready else "NOT_READY",
            },
            "readiness_matrix": {
                "research_software_infrastructure": "IMPLEMENTED_AND_VALIDATED",
                "academic_question_bank": bank["pilot_question_bank_status"],
                "institutional_research_approval": "VERIFIED" if verified_approvals > 0 else "NOT_OBTAINED",
                "participant_authorization": "CONTROLS_IMPLEMENTED_ZERO_ENROLLED" if verified_consents == 0 else "ACTIVE_CONSENTS_PRESENT",
                "statistical_study_design": "DOCUMENTED_PRE_PILOT",
                "scientific_dataset_availability": "ZERO_OBSERVATIONS",
                "scientific_ml_training": "NOT_READY",
            },
        }
