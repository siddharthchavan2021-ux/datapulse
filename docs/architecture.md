# DataPulse System Architecture

## High-Level Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Vite<br/>(@xyflow/react, lucide-react)"] -->|HTTP JSON| API["FastAPI Backend<br/>(uvicorn, SQLAlchemy 2.0)"]
    API --> SIM["Simulation & Lifecycle Service"]
    API --> REC["Reconciliation Engine"]
    API --> RCA["RCA Ranking Engine"]
    API --> TRUST["Trust & Purpose Policy Engine"]
    API --> GOV["Governance Service"]
    SIM --> DB[("PostgreSQL 16<br/>(Docker Volume)")]
    REC --> DB
    RCA --> DB
    TRUST --> DB
    GOV --> DB
```

Docker Compose manages **PostgreSQL 16** only (`postgres:16-alpine`). FastAPI and Vite run directly on the host for fast local development on an 8 GB RAM Windows laptop.

## Seeded Data Lineage

```mermaid
flowchart LR
    RO["raw_orders<br/>(table · Commerce)"] -->|transforms| STG["stg_orders_enriched<br/>(view · Commerce)"]
    RC["raw_customers<br/>(table · Customer)"] -->|enriches| STG
    RP["raw_payments<br/>(table · Finance)"] -->|reconciles| STG
    STG -->|aggregates| MART["daily_revenue_summary<br/>(mart · Finance)"]
    RP -->|verifies_settlements| MART
```

## Incident Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> OPEN: Simulate failure / decline / unavailable source
    OPEN --> OPEN: Repeated trigger (idempotent, no duplicate)
    OPEN --> RECOVERING: Recover pipeline
    RECOVERING --> RESOLVED: Healthy checks & reconciliation verified
    RESOLVED --> OPEN: New failure creates new unique INC-XXXX
```

## Trust Evaluation Workflow

```mermaid
flowchart TD
    A["Monitoring Checks<br/>(Freshness & Volume)"] --> H["Asset Health Score<br/>(0-100, 4 dimensions)"]
    L["Lineage Topology &<br/>Upstream Health"] --> H
    M["Catalog Metadata<br/>(Not formal approval)"] --> H
    H --> P["Purpose Policy Engine<br/>(5 business purposes)"]
    R["Source-to-Destination<br/>Reconciliation"] --> P
    G["Human Governance Decisions<br/>(Informational only)"] --> P
    P --> OUT["RECOMMENDED_FOR_USE /<br/>USE_WITH_CAUTION /<br/>HOLD_FOR_REVIEW /<br/>INSUFFICIENT_EVIDENCE"]
```

## Human Governance Workflow

```mermaid
flowchart LR
    E["Observability + RCA + Trust<br/>Evidence"] --> F["Automated Governance Finding<br/>(Idempotent by finding_key)"]
    F --> H["Human Reviewer<br/>(Manual name + mandatory note)"]
    H -->|Approved / Rejected / Needs Review| D[("Append-Only<br/>governance_decisions")]
    D -.->|Independent — does NOT mutate| E
```
