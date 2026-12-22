# DataPulse REST API Reference

Base prefix: `/api/v1` (interactive OpenAPI docs at `http://localhost:8000/docs`).

| Module | Method & Path | Purpose |
| --- | --- | --- |
| Health | `GET /health` | FastAPI liveness check |
| Health | `GET /health/db` | PostgreSQL `SELECT 1` connectivity check |
| Dashboard | `GET /dashboard/summary` | Live metrics, trust/monitoring distributions, recent incidents & decisions |
| Simulation | `GET /simulation/status` | Current persisted simulation mode, batch ID, and active incident |
| Simulation | `POST /simulation/normal` | Emit healthy checks and resolve active incident |
| Simulation | `POST /simulation/failure` | Body `{ "scenario": "pipeline_failure" \| "business_decline" \| "source_unavailable" }` (idempotent per active scenario) |
| Simulation | `POST /simulation/recover` | Recover pipeline, verify downstream checks, resolve incident without auto-approving governance |
| Simulation | `POST /simulation/reset` | Body `{ "confirm": true }` — reset synthetic demo state to baseline `INC-0001` |
| Discovery | `GET /assets` | List assets (`search`, `domain`, `asset_type`) |
| Discovery | `GET /assets/{id_or_slug}` | Asset metadata, columns, and direct lineage refs |
| Lineage | `GET /lineage` | Full DAG nodes & directed edges from PostgreSQL |
| Lineage | `GET /lineage/{id_or_slug}` | Direct & transitive upstream/downstream subgraph |
| Lineage | `GET /lineage/impact/{incident_code}` | Incident-aware impact classification (cycle-safe BFS) |
| Observability | `GET /observability` | Latest 10 checks (`asset`, `signal_type`, `status`) + lineage correlations |
| Observability | `GET /observability/history` | Historical checks (`asset`, `signal_type`, `status`, `order`, `limit`) |
| Observability | `GET /observability/{id_or_slug}` | Single-asset configs, latest checks, and history |
| Reconciliation | `GET /reconciliation` | Batch reconciliation records (`destination`, `status`, `latest_only`, `limit`) |
| Reconciliation | `POST /reconciliation/evaluate` | Pure evaluation endpoint for custom source/destination inputs |
| Incidents | `GET /incidents` | Unique persisted incident occurrences (`active_only`) |
| Incidents | `GET /incidents/{incident_code}` | Incident snapshot, lifecycle timeline, and linked governance findings |
| RCA | `GET /rca/incidents` | Dynamically derived active investigations |
| RCA | `GET /rca/incidents/{incident_id}` | 4-factor ranked candidates, healthy upstreams, impact paths, evidence |
| RCA | `GET /rca/analysis/{incident_code}` | Supporting, contradicting, and missing evidence with reconciliation diagnosis |
| Trust | `GET /trust` | Overall trust summary, scoring rules, and filterable health scores |
| Trust | `GET /trust/purposes` | Configurable business-purpose policy catalog |
| Trust | `GET /trust/{id_or_slug}` | Asset health dimension breakdown and separate upstream advisories |
| Trust | `GET /trust/{id_or_slug}/assessment` | Purpose-aware recommendation (`purpose`, `reporting_period`, `verified_historical_snapshot`) |
| Governance | `GET /governance/findings` | List findings (`status`, `severity`, `asset`, `review_state`) |
| Governance | `GET /governance/findings/{id}` | Finding detail, evidence snapshot, and immutable decision history |
| Governance | `POST /governance/findings/{id}/decisions` | Append human decision (`approved` \| `rejected` \| `needs_review`, manual name, note ≥ 10 chars) |
| Governance | `GET /governance/history` | Global chronological human decision audit log |
