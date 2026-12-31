# EduNavika — Stage 1.7.12.1: Near-Domain OOD Validation & Evidence Gate Robustness

**Date:** 2026-12-30 | **Mode:** Strictly Read-Only (zero production source edits, zero DB writes, zero commits/pushes)  
**Final Verdict:** **`PARTIALLY READY — MORE EVALUATION REQUIRED`**

## Summary
- **Dataset:** `85` new independent queries (`15` Physics P1, `15` Chemistry, `10` Physics P2 unanswerable, `15` paraphrased ID, `10` ambiguous, `10` short/generic, `10` multi-concept ID) kept separate from the original `50`-query benchmark.
- **Corpus:** `157` real SQLAlchemy-loaded `Std 11 Physics (Part 2)` chunks (`stage1711_clone.db`).
- **Latency:** `124.5 ms` total (`1.47 ms/query`).
- **Section-role leakage:** **`LEAKED = 0`**.

## Policy Comparison (Binary ID vs. OOD; `AMBIGUOUS` reported as abstention)

| Policy | ID Recall | Near-Domain OOD FPR (95% Wilson CI) | Precision | F1 | Ambiguous Pass | Short Pass |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| A: `score >= 5.0` | `100.0%` | `28/40` (`70.0%`, `[55%, 82%]`) | `47.2%` | `64.1%` | `5/10` | `0/10` |
| B: `cov >= 0.40` | `84.0%` | `11/40` (`27.5%`, `[16%, 43%]`) | `50.0%` | `62.7%` | `8/10` | `10/10` |
| C: `score>=5.0 & cov>=0.40` | `84.0%` | `11/40` (`27.5%`, `[16%, 43%]`) | `65.6%` | `73.7%` | `4/10` | `0/10` |
| **D: `C & >=2 terms & >=2 docs`** | **`84.0%`** | **`11/40` (`27.5%`, `[16%, 43%]`)** | **`65.6%`** | **`73.7%`** | **`0/10`** | **`0/10`** |
| **E: `C & nq>=3` (abstain short)** | **`84.0%`** | **`11/40` (`27.5%`, `[16%, 43%]`)** | **`65.6%`** | **`73.7%`** | **`0/10`** | **`0/10`** |

## Key Per-Category Findings (Policy D / E)
- `ID_MULTI`: `10/10` (`100%`) | `ID_PARAPHRASE`: `11/15` (`73.3%`)
- `P1_NEAR_OOD`: `7/15` (`46.7%` FPR) | `CHEM_NEAR_OOD`: `1/15` (`6.7%` FPR) | `P2_UNANS_OOD`: `3/10` (`30.0%` FPR)
- `AMBIGUOUS`: `0/10` (cleanly abstained) | `SHORT_GEN`: `0/10` (cleanly abstained)

## Recommendation
Do **not** implement Option C alone yet as the final production gate — **Policy D/E** is strictly safer because it eliminates ambiguous/short false positives (`4/10 → 0/10`), and **near-domain Physics P1 vs P2 separation (`7/15` FPR) requires either chapter/volume scoping or dense semantic reranking** once FAISS/embeddings are available.

## Protected DB Checksums (Unchanged)
- `edunavika.db`: `993F218F5BF15FDCFB2A9F3BFD19B4DEBB4F77D94EB9C35490BC09894F70AF4C`
- `data/edunavika_runtime.db`: `F9790B9F60FE624B9178CAC48F499357A2C86CC488E29188B312D1D46109E68A`
- `data/ce3b_staging.db`: `84831B7BC910C052AA2C15D68F57D8803949A0F370238888B7D438774CE701B1`
