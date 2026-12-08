# Dataset Generation & Final Verification Report: AI Smart Chemistry Laboratory (v2)

**Report Date:** 2026-11-29  
**Project Root:** `C:\Users\yashh\OneDrive\Desktop\AI-SMART-CHEM-LAB`  
**Primary Output File:** `C:\Users\yashh\OneDrive\Desktop\AI-SMART-CHEM-LAB\data\processed\smart_chem_lab_dataset.csv`  
**Companion Spreadsheet:** `C:\Users\yashh\OneDrive\Desktop\AI-SMART-CHEM-LAB\data\processed\smart_chem_lab_dataset.xlsx`  
**Target Specification:** 10,000 rows, 50 columns (44 original + 6 additive), chronological 70/15/15 split.

---

## 1. Executive Summary & Verification Metrics

This report documents the generation and validation of the unified dataset for the **AI-Powered Digital Twin for Smart Chemistry Laboratory** project.

The generation pipeline (`scripts/generate_dataset.py`) preserves 100% of the 120 original reaction seed records verbatim on all physical values, generates 9,880 physics-informed synthetic extension records, and produces exactly 10,000 primary data rows across 50 columns (44 existing columns preserved in order, plus 6 additive recipe and yield columns).

All timestamps are strictly $\le$ current date (November 2026), eliminating the previous future date anomaly (2029–2030).

### Core Generation & Audit Statistics

| Metric | Target Specification | Verified Output | Status |
|---|---|---|---|
| **Verified Project Root** | `C:\Users\yashh\OneDrive\Desktop\AI-SMART-CHEM-LAB` | `C:\Users\yashh\OneDrive\Desktop\AI-SMART-CHEM-LAB` | **VERIFIED** |
| **Primary Dataset Path** | `data/processed/smart_chem_lab_dataset.csv` | `data/processed/smart_chem_lab_dataset.csv` (5,745,548 bytes) | **VERIFIED** |
| **Spreadsheet Companion Path** | `data/processed/smart_chem_lab_dataset.xlsx` | `data/processed/smart_chem_lab_dataset.xlsx` (2,455,234 bytes) | **VERIFIED** |
| **Original Seed Records Preserved** | 120 | 120 (100.0% preserved verbatim) | **VERIFIED** |
| **Synthetic Records Generated** | 9,880 | 9,880 | **VERIFIED** |
| **Total Primary Dataset Rows** | Exactly 10,000 | Exactly 10,000 data rows (excluding header) | **VERIFIED** |
| **Total Column Count** | 50 (44 Original + 6 Additive) | 50 columns | **VERIFIED** |
| **Timestamp Range** | All $\le$ 2026-11-29 | 2026-01-01T08:00:00.000Z to 2026-11-21T11:02:00.000Z | **VERIFIED** |
| **Train / Val / Test Splits** | 7,000 / 1,500 / 1,500 (70% / 15% / 15%) | 7,000 / 1,500 / 1,500 (sum = 10,000, 0 overlap) | **VERIFIED** |
| **Outcome Class Mix** | SUCCESSFUL 65–78%, UNSTABLE 10–17%, INCOMPLETE_OR_FAILED 10–17% | SUCCESSFUL: 73.25%, UNSTABLE: 14.68%, INCOMPLETE_OR_FAILED: 12.07% | **VERIFIED** |

---

## 2. Generative Modeling & Causal Recipe Assumptions

In v1 of the dataset, experiment failures were almost entirely driven by randomly injected sensor faults, meaning recipe parameters provided no predictive signal to pre-run models (macro-F1 was 0.316 vs 0.900 majority baseline). In v2:

1. **Latent Recipe Risk ($R_{\text{recipe}}$):**
   Formulated from recipe departures from chemical reaction archetype optima:
   $$R_{\text{recipe}} = 0.34 \cdot r_{\text{temp}} + 0.24 \cdot r_{\text{dur}} + 0.16 \cdot r_{\text{conc}} + 0.10 \cdot r_{\text{cat}} + 0.08 \cdot r_{\text{stir}} + 0.08 \cdot r_{\text{wear}}$$
   Where:
   - $r_{\text{temp}} = |T_{\text{setpoint}} - T_{\text{opt}}| / 10.0$
   - $r_{\text{dur}} = |\ln(\text{duration\_s} / \text{duration\_nominal})| / 0.7$
   - $r_{\text{conc}} = |c - c_{\text{opt}}| / c_{\text{opt}}$
   - $r_{\text{cat}} = |\text{cat} - \text{cat}_{\text{opt}}| / \max(0.5, \text{cat}_{\text{opt}})$
   - $r_{\text{stir}} = |\text{rpm} - \text{rpm}_{\text{opt}}| / \text{rpm}_{\text{opt}}$
   - $r_{\text{wear}} = (\text{runtime\_hours} / 1000.0) \times 0.4$

2. **Decoupled Outcome Determination:**
   `determine_process_outcome` evaluates physical measurements and recipe parameters:
   - Total risk = $R_{\text{recipe}} + \text{runtime physical telemetry penalties}$
   - Acute physical extremes (e.g. thermal runaway $T_{\text{sensor}} - T_{\text{setpoint}} \ge 18^\circ\text{C}$, vessel overpressure $> 148$ kPa, excessive pump vibration $> 4.8$ mm/s) immediately trigger `INCOMPLETE_OR_FAILED`.
   - Thresholds:
     - Total Risk $\ge 0.72$: `INCOMPLETE_OR_FAILED`
     - Total Risk $\ge 0.48$: `UNSTABLE`
     - Otherwise: `SUCCESSFUL`
   - Yield percentage:
     $$\text{yield\_pct} = \text{clamp}(97.0 - 45.0 \cdot R_{\text{recipe}} + \mathcal{N}(0, 1.8), 12.0, 99.8)$$

3. **AST Audit & Zero Target Leakage:**
   `determine_process_outcome` never reads `anomaly_injected_label`, `anomaly_type_simulated`, `digital_twin_state`, or any sensor status flag. It operates solely on continuous physical measurements and recipe values. Toggling anomaly flags leaves outcome 100% invariant when physical readings are held constant.

---

## 3. Synthetic Data Disclosure

All data within `smart_chem_lab_dataset.csv`, `train.csv`, `validation.csv`, and `test.csv` are synthetically generated for educational demonstration, digital twin simulation, and machine learning benchmarking purposes. Thresholds and reaction operational envelopes represent software simulation modeling parameters and do not constitute certified industrial chemical plant safety limits.
