# EduNavika — Stage 1.7.22: Verified PYQ Reconstruction Plan

Scope for Stage 1.7.22 (NOT executed in Stage 1.7.21):
1. Deduplicate and reconcile `257` excess rows across `JEE_ADV_2023_P1_EN` (`128`/`51`), `JEE_ADV_2024_P1_EN` (`130`/`51`), and `JEE_ADV_2025_P1_EN` (`144`/`43`, mixed P1/P2).
2. Reconcile official answer keys once acquired from official portals (`jeemain.nta.nic.in`, `jeeadv.ac.in`, `neet.nta.nic.in`).
3. Preserve question-level provenance, marking policies, and diagram links across `SCQ`, `MULTIPLE_CORRECT`, `NUMERICAL`, and `MATCHING`.
4. Maintain fail-closed `rights_status` gating (never auto-clearing `PENDING_LEGAL_REVIEW`).
