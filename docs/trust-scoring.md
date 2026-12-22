# Trust Scoring & Purpose-Aware Assessment Methodology

DataPulse strictly separates **Asset Health Score** from **Purpose-Specific Usage Recommendation**.

## 1. Asset Health Score (`0–100`, configurable via `TrustScoringConfig`)

| Dimension | Max Pts | Evidence Source | Notes |
| --- | --- | --- | --- |
| Freshness | `30` | Latest `freshness` check | `healthy=30`, `warning=15`, `failed=0`, missing=`0` (`missing_evidence`) |
| Data Quality (Volume) | `25` | Latest `volume` check | Schema drift, null-ratio, and distribution checks are **not implemented yet** |
| Lineage & Provenance | `25` | `source_system`, edges, upstream health | Source (`+10`), connected (`+5`), upstream clean (`+10`) / warning or transitive anomaly (`+5`) / direct failed (`0`) |
| Governance Metadata | `20` | `owner`, descriptions, column docs, tags | Measures **metadata completeness only**; `Governance Approval: Not Recorded` |

Status thresholds: **`Trusted` ≥ 80** *(only when monitoring evidence is complete)*, **`Needs Attention` 50–79.9** *(or capped if monitoring evidence is missing)*, **`Low Trust` < 50**.

Baseline PostgreSQL scores under `INC-0001` (`pipeline_failure`):
- `raw_orders`: **45.0 / 100 (`Low Trust`)**
- `stg_orders_enriched`: **75.0 / 100 (`Needs Attention`)**
- `daily_revenue_summary`: **95.0 / 100 (`Trusted`, direct healthy, 2 upstream advisories)**
- `raw_customers`, `raw_payments`: **100.0 / 100 (`Trusted`)**

## 2. Purpose-Specific Usage Recommendation (Advisory Only)

Policy-based evaluation (`/api/v1/trust/{asset}/assessment?purpose=...`) considers asset health, upstream failures/warnings, reconciliation status, reporting period, and governance state without asset-specific hardcoding:

- `daily_revenue_reporting` — holds on direct/upstream critical failures or reconciliation mismatch.
- `financial_reconciliation` — holds on upstream failures, warnings, or reconciliation mismatch.
- `executive_reporting` — holds on upstream failures, warnings, or reconciliation mismatch.
- `exploratory_analysis` — allows `USE_WITH_CAUTION` so analysts can investigate active issues.
- `historical_trend_analysis` — returns `RECOMMENDED_FOR_USE` when pinned to a **verified historical snapshot**, or `INSUFFICIENT_EVIDENCE` when historical verification is unavailable.

*Advisory notice: DataPulse does not technically block downstream queries or BI publication.*
