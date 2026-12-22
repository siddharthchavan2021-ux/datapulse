# Root Cause Analysis & Reconciliation Methodology

## Deterministic 4-Factor Plausibility Ranking (`0–100`)

RCA never claims proven causation or calibrated probability. Candidates are ranked transparently using:

1. **Signal Severity (`35 pts`):** Active `failed` checks (`+17.5` each) and `warning` checks (`+8.0` each), capped at `35`.
2. **Upstream Position (`25 pts`):** `+25` if no upstream asset has active anomalies; `+5` if an upstream dependency is already failing/warning.
3. **Earliest Onset Timing (`20 pts`):** `+20` for earliest non-healthy timestamp across multi-interval history, decaying for later onsets; `0` when history is missing (caps plausibility at `Low Plausibility (Incomplete Evidence)`).
4. **Downstream Correlation & Deviation Magnitude (`20 pts`):** `+10` if correlated downstream anomaly exists + up to `+10` scaled from max relative deviation %.

## Source-to-Destination Reconciliation

Low record volume does **not** automatically mean a pipeline failed. `reconciliation_engine.py` evaluates:

| Scenario | Source vs. Dest | Diagnosis Status |
| --- | --- | --- |
| Pipeline failure | `12,400` vs. `2,150` (`17.34%`) | `mismatch` — Potential Incomplete Ingestion |
| Business decline | `2,150` vs. `2,150` (baseline `12,400`) | `possible_business_decline` — Source Matches |
| Missing source | `N/A` vs. `2,150` | `insufficient_evidence` |
| Filtering rule | `12,400` src, `12,000` exp, `12,000` dst | `legitimate_transformation` |
| Zero expected | `0` vs. `0` / `0` vs. `5` | `matched` / `unexpected_surplus` |
| Interval mismatch | Different reporting windows | `interval_mismatch` |
| Content mismatch | Equal counts, unequal amounts/duplicates | `content_mismatch` |

In `/api/v1/rca/analysis/{incident_code}`, matching source/destination counts surface as **contradicting evidence** against an ingestion failure, and missing source counts surface as **missing evidence**, lowering plausibility to **`Low`**.
