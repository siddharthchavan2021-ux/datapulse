# DataPulse — Team NEXORA

**WCE Hackathon 2027 · Expert Track · Problem Statement PS02**  
*Intelligent Enterprise Data Trust & Autonomous Operations Platform*

DataPulse is a lightweight, explainable enterprise data intelligence prototype built to answer one central operational question:

> **"Can I trust this data for the decision I am about to make?"**

All domain data and incidents are **synthetic, reproducible demo records** stored in PostgreSQL 16 — clearly labelled throughout the UI and APIs.

---

## Core Capabilities Implemented

1. **Overview Dashboard (`/api/v1/dashboard/summary`)** — Live database-driven counts (assets, trust distribution, active incidents vs. failed/warning/healthy checks, pending governance reviews), recent incidents, critical assets, recent decisions, and clickable cross-module navigation.
2. **Data Discovery (`/api/v1/assets`)** — Searchable catalog of 5 interconnected synthetic assets (`raw_orders`, `raw_customers`, `raw_payments`, `stg_orders_enriched`, `daily_revenue_summary`) with business/technical descriptions, ownership, schemas, columns, tags, and update frequencies.
3. **Data Lineage (`/api/v1/lineage`, `/api/v1/lineage/impact/{incident_code}`)** — Interactive `@xyflow/react` left-to-right DAG with directional relationship types, cycle-safe BFS traversal, and accessible **incident-aware impact assessment** (Red / Orange / Yellow / Green / Grey + icons & text labels) distinguishing confirmed failures from potential downstream impact.
4. **Operational Observability & Reconciliation (`/api/v1/observability`, `/api/v1/reconciliation`)** — Configurable threshold-based freshness and volume monitoring across 4 chronological intervals, plus a **Source-to-Destination Reconciliation Engine** distinguishing incomplete ingestion (`17.34%`) from genuine business decline (`100%` matched), unavailable source evidence, zero expected records, surplus records, content/amount mismatches, interval mismatches, and legitimate filtering transformations.
5. **Interactive Incident Simulation & Recovery (`/api/v1/simulation/*`)** — Backend-persisted controls to switch between **Normal Operation**, **Simulate Failure** (*Pipeline Failure*, *Business Decline*, *Source Unavailable*), **Recover Pipeline**, and **Reset Demo** (requires explicit confirmation). Repeated clicks never duplicate active incidents; recovery never auto-approves governance findings.
6. **Root Cause Analysis & Incident History (`/api/v1/rca/*`, `/api/v1/incidents/*`)** — Deterministic 4-factor plausibility ranking (`0–100`) paired with unique persisted incident occurrences (`INC-0001`, `INC-0002`, …), chronological lifecycle timelines (`OPEN → RECOVERING → RESOLVED`), supporting/contradicting/missing evidence, checked healthy upstreams, and explicit non-causation disclaimers.
7. **Purpose-Aware Trust Center (`/api/v1/trust`, `/api/v1/trust/{asset}/assessment`)** — Separates the **Asset Health Score** (Freshness 30 / Volume Quality 25 / Lineage & Provenance 25 / Governance Metadata 20) from policy-based **Purpose-Specific Usage Recommendations** (*Daily Revenue Reporting*, *Financial Reconciliation*, *Executive Reporting*, *Exploratory Data Analysis*, *Historical Trend Analysis*).
8. **Human-in-the-Loop Governance (`/api/v1/governance/*`)** — Idempotent automated findings linked to incident occurrences, append-only human decision history (`Approved`, `Rejected`, `Needs Review`) requiring manual reviewer name and rationale note. Decisions **never** alter automated scores or monitoring results.

---

## Technology Stack (Tested Local Versions)

- **Frontend:** React, TypeScript, Vite, `@xyflow/react`, `lucide-react` — tested with **Node.js `v24.18.0`**
- **Backend:** Python, FastAPI, SQLAlchemy 2.0, Pydantic v2, Uvicorn — tested with **Python `3.13.14`**
- **Database:** **PostgreSQL 16** (`postgres:16-alpine` via Docker Compose; Docker Compose runs **PostgreSQL only**, while FastAPI and Vite run locally)
- **Testing:** Pytest + HTTPX (isolated in-memory SQLite fixtures)

---

## Local Setup

### 1. Start PostgreSQL 16 (Docker Compose)
```powershell
$env:POSTGRES_PASSWORD = "<your_local_dev_password>"
docker compose up -d postgres
```
*(If the `datapulse-postgres` container and `datapulse_datapulse_pgdata` volume already exist, existing records are preserved.)*

### 2. Configure & Start FastAPI Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit backend/.env locally to set DATABASE_URL matching your POSTGRES_PASSWORD.
uvicorn app.main:app --reload
```
Tables, safe migrations, synthetic catalog/observability seeds, baseline reconciliation (`BATCH-SEED-001`), `INC-0001`, and governance findings initialize idempotently on startup.

### 3. Start React Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 (API docs at http://localhost:8000/docs).

---

## Verification & Testing

- **Backend tests:**
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Frontend TypeScript check & production build:**
  ```powershell
  cd frontend
  npm run build
  ```

---

## Documentation

- [System Architecture & Diagrams](docs/architecture.md)
- [Trust Scoring & Purpose Policies](docs/trust-scoring.md)
- [Root Cause Analysis & Reconciliation](docs/root-cause-analysis.md)
- [API Reference](docs/api-reference.md)
- [3–5 Minute Hackathon Demo Guide](docs/demo-guide.md)

---

## Current Limitations & Future Scope

- All assets, metrics, batches, and incidents are **synthetic demo data** — no live warehouse connectors or CDC log scrapers are connected yet.
- Data quality covers **freshness and volume**; schema drift, null-ratio checks, and distribution validation are planned next.
- Reviewer names are **manually entered**; authentication, SSO, and RBAC are not implemented.
- Trust recommendations are **advisory only** and do not technically block BI/SQL publication.
- No automated background scheduler or alerting webhooks (Slack/PagerDuty/email) are configured.
