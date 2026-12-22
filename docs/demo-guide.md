# DataPulse 3–5 Minute Hackathon Demo Guide

1. **Overview (`Normal` baseline)** — Click **Normal** in the top **Demo Simulator** bar. Point out all 9 live DB-driven metrics (`5` assets, `10` healthy checks, `0` active incidents) and click any card to demonstrate filtered navigation.
2. **Data Discovery** — Open `raw_orders`. Show business vs. technical descriptions, owner (`Priya Nair`), update frequency (`Every 15 minutes`), column schema, and lineage links.
3. **Data Lineage** — Show the interactive left-to-right `@xyflow/react` DAG: `raw_orders`, `raw_customers`, `raw_payments` → `stg_orders_enriched` → `daily_revenue_summary`.
4. **Simulate Pipeline Failure** — Select **Pipeline Failure** and click **Simulate**. Note the unique incident code (`INC-XXXX`) and batch ID.
5. **Overview + Observability** — Return to Overview to show live updates (`2` failed checks, `1` warning, `1` active incident — distinguishing checks from incidents!). Open Observability to inspect the `128 min` lag, `2,150` rows (`-82.7%`), and **Source-to-Destination Reconciliation** (`12,400` vs. `2,150` = `17.34%`).
6. **Alternative Diagnosis (Optional WOW moment)** — Switch scenario to **Business Decline** (`2,150` vs. `2,150` = `100%` matched) and show how RCA surfaces **contradicting evidence** and lowers ingestion-failure plausibility to **`Low`**.
7. **Root Cause Analysis** — Select the pipeline failure incident and walk through the 4-factor plausibility breakdown, healthy upstream checks (`raw_customers`, `raw_payments`), and chronological lifecycle timeline.
8. **Incident-Aware Lineage Impact** — Click **Impact Lineage** to show Red (`raw_orders` critical origin), Yellow (`stg_orders_enriched` warning), Orange (`daily_revenue_summary` potential impact), and Green (healthy independent sources). Toggle **Impacted only**.
9. **Purpose-Aware Trust Center** — Select `daily_revenue_summary` (`95/100` local health!). Switch **Business Purpose**:
   - *Daily Revenue Reporting* → **`HOLD_FOR_REVIEW`**
   - *Exploratory Data Analysis* → **`USE_WITH_CAUTION`**
   - *Historical Trend Analysis* → *Verified Historical Snapshot* → **`RECOMMENDED_FOR_USE`**
10. **Human Governance Review** — Open Governance, enter a manual reviewer name + rationale note, and click **Approve** or **Needs Review**. Show the preserved append-only audit log and note trust scores stay unchanged.
11. **Recover Pipeline** — Click **Recover** in the simulator bar. Verify all 10 checks return **Healthy**, the incident transitions to **`RESOLVED`**, and the human governance decision remains preserved (never auto-approved!).
12. **Reset Demo (Optional)** — Click **Reset Demo** → **Confirm Reset** to restore the reproducible baseline (`INC-0001`).
