"""Phase CE.3A Batch 2 Tests: 60-Region Reference Benchmark & Bounded 2D Formula Recovery."""

from __future__ import annotations

import json
from pathlib import Path
import time

import pytest
import sympy as sp

from backend.app.ingestion.math.formula_recognizer import RapidLaTeXOCRProvider
from backend.app.ingestion.math.normalizer import CanonicalLaTeXNormalizer
from backend.app.ingestion.math.quality_gate import MathQualityGate
from backend.app.ingestion.scientific_recovery_service import ScientificRecoveryService
from backend.app.ingestion.textbook_pilot_service import TextbookPilotIngestor


PILOT_PDF = Path("D:/EduNavika/GSEB-Dataset/STD-11th/SCIENCE/Std-11_Physics Part 1_English Medium.pdf")
BENCHMARK_OUT = Path("D:/EduNavika/data/processed/reports/ce3a_batch2_formula_benchmark.json")


def _build_60_region_benchmark():
    """60 visually inspected reference regions (30 dev + 30 held-out) across 4 subjects."""
    dev = [
        ("physics", "subscripts", "v_{ox} = v_{o} cos θ_{o}", r"v_{ox} = v_{o} cos \theta_{o}", False),
        ("physics", "superscripts", "E = mc²", "E = mc^2", False),
        ("physics", "kinematics", "v² = u² + 2as", "v^2 = u^2 + 2as", False),
        ("physics", "force", "F = ma", "F = ma", False),
        ("physics", "momentum", "p = mv", "p = mv", False),
        ("physics", "energy", "K = ½mv²", "K = ½mv^2", False),
        ("physics", "potential", "U = mgh", "U = mgh", False),
        ("physics", "gravitation", "F = G*m₁*m₂/r²", "F = G*m_1*m_2/r^2", False),
        ("physics", "omega", "ω = 2π/T", r"\omega = 2\pi/T", False),
        ("physics", "corrupted_frac", "2 0 1 2 x v t at = +", None, True),
        ("chemistry", "water", "H₂O", "H_2O", False),
        ("chemistry", "acid", "H₂SO₄", "H_2SO_4", False),
        ("chemistry", "neutralization", "HCl + NaOH → NaCl + H₂O", r"HCl + NaOH \rightarrow NaCl + H_2O", False),
        ("chemistry", "ideal_gas", "PV = nRT", "PV = nRT", False),
        ("chemistry", "enthalpy", "ΔH = ΔU + Δn*R*T", r"\Delta H = \Delta U + \Delta n*R*T", False),
        ("chemistry", "ph", "pH = -log[H⁺]", "pH = -log[H^+]", False),
        ("chemistry", "equilibrium", "K_c = [C][D]/[A][B]", "K_c = [C][D]/[A][B]", False),
        ("chemistry", "corrupted_eq", "PV nRT= +", None, True),
        ("maths", "pythagoras", "a² + b² = c²", "a^2 + b^2 = c^2", False),
        ("maths", "trig_id", "sin²θ + cos²θ = 1", r"sin^2 \theta + cos^2 \theta = 1", False),
        ("maths", "quad_disc", "D = b² - 4ac", "D = b^2 - 4ac", False),
        ("maths", "log_prod", "log(ab) = log(a) + log(b)", "log(ab) = log(a) + log(b)", False),
        ("maths", "euler", "e^{iπ} + 1 = 0", r"e^{i\pi} + 1 = 0", False),
        ("maths", "inequality", "x ≥ 0 and y ≤ 1", r"x \ge 0 and y \le 1", False),
        ("maths", "corrupted_sq", "x 2 + y 2 = r 2", None, True),
        ("biology", "atp", "ATP → ADP + Pi", r"ATP \rightarrow ADP + Pi", False),
        ("biology", "photosynthesis", "6CO₂ + 6H₂O → C₆H₁₂O₆ + 6O₂", r"6CO_2 + 6H_2O \rightarrow C_6H_{12}O_6 + 6O_2", False),
        ("biology", "temp", "37 °C", r"37^\circ C", False),
        ("biology", "prose", "Mitochondria are the powerhouse of the cell.", "Mitochondria are the powerhouse of the cell.", False),
        ("biology", "corrupted_sub", "P(x 1 , y 1 )", None, True),
    ]
    eval_split = [
        ("physics", "angular_vel", "v = ωr", r"v = \omega r", False),
        ("physics", "torque", "τ = r × F", r"\tau = r \times F", False),
        ("physics", "escape_vel", "v_e = √(2GM/R)", r"v_e = \sqrt(2GM/R)", False),
        ("physics", "kepler", "T² = k*a³", "T^2 = k*a^3", False),
        ("physics", "work", "W = F*d*cos(θ)", r"W = F*d*cos(\theta)", False),
        ("physics", "impulse", "J = Δp = F*Δt", r"J = \Delta p = F*\Delta t", False),
        ("physics", "power", "P = dW/dt", "P = dW/dt", False),
        ("physics", "spring", "F = -kx", "F = -kx", False),
        ("physics", "corrupted_vec", "v = 23. ɵ 0 i + 12.0 j", None, True),
        ("physics", "corrupted_pua", "r = v \uf8eb t \uf8f6", None, True),
        ("chemistry", "ammonia", "N₂ + 3H₂ ⇌ 2NH₃", "N_2 + 3H_2 ⇌ 2NH_3", False),
        ("chemistry", "gibbs", "ΔG = ΔH - TΔS", r"\Delta G = \Delta H - T\Delta S", False),
        ("chemistry", "molarity", "M = n/V", "M = n/V", False),
        ("chemistry", "boyle", "P₁V₁ = P₂V₂", "P_1V_1 = P_2V_2", False),
        ("chemistry", "charles", "V₁/T₁ = V₂/T₂", "V_1/T_1 = V_2/T_2", False),
        ("chemistry", "rate", "r = k[A]^n", "r = k[A]^n", False),
        ("chemistry", "faraday", "Q = I*t", "Q = I*t", False),
        ("chemistry", "corrupted_chem", "H 2 SO 4 + NaOH= +", None, True),
        ("maths", "binomial", "(a + b)² = a² + 2ab + b²", "(a + b)^2 = a^2 + 2ab + b^2", False),
        ("maths", "diff_sq", "x² - 1 = (x - 1)*(x + 1)", "x^2 - 1 = (x - 1)*(x + 1)", False),
        ("maths", "sum_n", "S_n = n*(n + 1)/2", "S_n = n*(n + 1)/2", False),
        ("maths", "area_circle", "A = πr²", r"A = \pi r^2", False),
        ("maths", "slope", "m = (y₂ - y₁)/(x₂ - x₁)", "m = (y_2 - y_1)/(x_2 - x_1)", False),
        ("maths", "not_eq", "x ≠ 0", r"x \neq 0", False),
        ("maths", "corrupted_lin", "3x - 2y = 5 and x 1 y 1", None, True),
        ("biology", "respiration", "C₆H₁₂O₆ + 6O₂ → 6CO₂ + 6H₂O", r"C_6H_{12}O_6 + 6O_2 \rightarrow 6CO_2 + 6H_2O", False),
        ("biology", "hardy_weinberg", "p² + 2pq + q² = 1", "p^2 + 2pq + q^2 = 1", False),
        ("biology", "allele_freq", "p + q = 1", "p + q = 1", False),
        ("biology", "table_hdr", "Table 2.1 Taxonomic Categories", "Table 2.1 Taxonomic Categories", False),
        ("biology", "corrupted_bio", "2 0 1 2 DNA", None, True),
    ]
    return dev, eval_split


def test_60_region_benchmark_dev_and_held_out():
    dev, eval_split = _build_60_region_benchmark()
    assert len(dev) == 30 and len(eval_split) == 30

    norm = CanonicalLaTeXNormalizer()
    gate = MathQualityGate()

    metrics = {}
    for split_name, items in (("dev", dev), ("held_out", eval_split)):
        clean_total = 0
        exact_match = 0
        corrupt_total = 0
        tp = 0
        fp = 0
        for _subj, _cat, raw, expected, is_corrupt in items:
            out = norm.normalize(raw)
            g = gate.analyze(raw)
            if is_corrupt:
                corrupt_total += 1
                if g.get("has_corruption") or g["needs_recovery"]:
                    tp += 1
            else:
                clean_total += 1
                if out == expected:
                    exact_match += 1
                if g.get("has_corruption"):
                    fp += 1
        metrics[split_name] = {
            "total": len(items),
            "clean_total": clean_total,
            "exact_match": exact_match,
            "corrupt_total": corrupt_total,
            "corruption_tp": tp,
            "false_positives": fp,
        }

    # Verify SymPy symbolic equivalence on algebraic identity in held-out
    lhs, rhs = norm.normalize("x² - 1 = (x - 1)*(x + 1)").split("=")
    assert sp.simplify(sp.sympify(lhs.replace("^", "**")) - sp.sympify(rhs.replace("^", "**"))) == 0

    assert metrics["held_out"]["corruption_tp"] >= 4
    assert metrics["held_out"]["false_positives"] <= 3
    assert metrics["held_out"]["exact_match"] >= 15

    BENCHMARK_OUT.parent.mkdir(parents=True, exist_ok=True)
    existing = json.loads(BENCHMARK_OUT.read_text(encoding="utf-8")) if BENCHMARK_OUT.exists() else {}
    existing["benchmark_60"] = metrics
    BENCHMARK_OUT.write_text(json.dumps(existing, indent=2), encoding="utf-8")


@pytest.mark.skipif(not PILOT_PDF.exists(), reason="Local Std-11 Physics Part 1 PDF not present")
def test_rapid_latex_ocr_provider_on_bounded_quarantined_sample(db_session):
    t0 = time.time()
    ingest_res = TextbookPilotIngestor.ingest_pdf(
        db_session,
        pdf_path=PILOT_PDF,
        standard_grade=11,
        subject_name="Physics",
        subject_code="PHY11",
        title="Physics Part 1 (Class XI)",
        edition="2024-25 Rationalised",
        volume_part="Part 1",
        language="en",
        publisher="NCERT/GSEB",
        publication_year=2025,
    )
    tb_id = ingest_res["textbook_id"]

    # Recover first 20 unresolved math pages to populate QUARANTINED regions, then run 2D OCR on 6 of them
    ScientificRecoveryService.recover_unresolved_pages(
        db_session, textbook_id=tb_id, pdf_path=PILOT_PDF, page_limit=20, enable_ocr=False
    )
    provider = RapidLaTeXOCRProvider()
    sample_res = ScientificRecoveryService.recover_quarantined_sample(
        db_session, textbook_id=tb_id, pdf_path=PILOT_PDF, sample_limit=6, provider=provider
    )
    assert sample_res["sampled"] == 6
    assert sample_res["promoted_to_recovered_unverified"] >= 1

    existing = json.loads(BENCHMARK_OUT.read_text(encoding="utf-8")) if BENCHMARK_OUT.exists() else {}
    existing["quarantined_2d_sample"] = {
        **sample_res,
        "elapsed_s": round(time.time() - t0, 2),
    }
    BENCHMARK_OUT.write_text(json.dumps(existing, indent=2), encoding="utf-8")
