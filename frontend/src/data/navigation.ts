import type { ModulePlaceholderSpec, NavId, NavItem } from '../types/dashboard'

export const NAV_ITEMS: NavItem[] = [
  {
    id: 'overview',
    label: 'Overview',
    shortDescription: 'Executive snapshot & live system connectivity',
    group: 'workspace',
    isLiveBacked: true,
  },
  {
    id: 'scenarios',
    label: 'Scenarios',
    shortDescription: 'Select a failure scenario & inspect its dataset',
    group: 'workspace',
    navTag: 'New',
  },
  {
    id: 'discovery',
    label: 'Data Discovery',
    shortDescription: 'Asset catalog, schemas, ownership & tags',
    group: 'workspace',
    navTag: 'Demo',
  },
  {
    id: 'lineage',
    label: 'Data Lineage',
    shortDescription: 'Upstream & downstream dependency mapping',
    group: 'workspace',
    navTag: 'Demo',
  },
  {
    id: 'observability',
    label: 'Observability',
    shortDescription: 'Freshness, volume & schema drift checks',
    group: 'workspace',
    navTag: 'Demo',
  },
  {
    id: 'rca',
    label: 'Root Cause Analysis',
    shortDescription: 'Evidence-backed incident correlation',
    group: 'intelligence',
    navTag: 'Demo',
  },
  {
    id: 'trust',
    label: 'Trust Center',
    shortDescription: 'Transparent data confidence assessments',
    group: 'intelligence',
    navTag: 'Demo',
  },
  {
    id: 'governance',
    label: 'Governance',
    shortDescription: 'Policies, stewardship & sign-off history',
    group: 'intelligence',
    navTag: 'Demo',
  },
]

export const MODULE_PLACEHOLDERS: Record<Exclude<NavId, 'overview' | 'scenarios'>, ModulePlaceholderSpec> = {
  discovery: {
    id: 'discovery',
    title: 'Data Discovery',
    eyebrow: 'Catalog Workspace',
    summary:
      'Central catalog interface for searching enterprise tables, views, topics, and dashboards alongside metadata and data owners.',
    plannedEndpoint: '/api/v1/assets',
    previewKind: 'table',
    tableColumns: ['Asset Name', 'Schema', 'Domain', 'Owner', 'Trust Status', 'Last Synced'],
    capabilities: [
      {
        title: 'Metadata Inventory',
        description: 'Unified registration of warehouse tables, columns, descriptions, and technical classifications.',
      },
      {
        title: 'Ownership & Domains',
        description: 'Clear assignment of business owners, technical stewards, and domain boundaries per asset.',
      },
      {
        title: 'Faceted Search',
        description: 'Filter catalog entries by source system, sensitivity tags, freshness tier, and trust state.',
      },
    ],
  },
  lineage: {
    id: 'lineage',
    title: 'Data Lineage',
    eyebrow: 'Dependency Graph',
    summary:
      'Interactive upstream and downstream dependency explorer showing how source data flows through transformations into downstream assets.',
    plannedEndpoint: '/api/v1/lineage',
    previewKind: 'lineage',
    lineageStages: [
      {
        label: 'Stage 01 · Upstream',
        title: 'Source Systems',
        detail: 'Operational databases & ingestion connectors',
      },
      {
        label: 'Stage 02 · Processing',
        title: 'Transformations',
        detail: 'Pipelines, SQL models & quality checks',
      },
      {
        label: 'Stage 03 · Downstream',
        title: 'Consumption Assets',
        detail: 'Analytics tables, KPIs & executive reports',
      },
    ],
    capabilities: [
      {
        title: 'Impact Analysis',
        description: 'Identify downstream dashboards and reports affected before approving schema changes.',
      },
      {
        title: 'Pipeline Traceability',
        description: 'Inspect transformation jobs linking raw source schemas to curated analytical datasets.',
      },
      {
        title: 'Column-Level Context',
        description: 'Planned support for tracing critical business metrics back to originating fields.',
      },
    ],
  },
  observability: {
    id: 'observability',
    title: 'Observability',
    eyebrow: 'Quality & Telemetry',
    summary:
      'Continuous monitoring surface for pipeline freshness, row volume shifts, schema mutations, and distribution anomalies.',
    plannedEndpoint: '/api/v1/observability',
    previewKind: 'matrix',
    matrixItems: [
      {
        title: 'Freshness Monitors',
        description: 'SLA lag tracking for critical tables and pipelines',
        status: 'Awaiting API',
      },
      {
        title: 'Volume Anomalies',
        description: 'Row-count drift detection across ingestion runs',
        status: 'Awaiting API',
      },
      {
        title: 'Schema Drift',
        description: 'Column additions, removals, and type changes',
        status: 'Awaiting API',
      },
      {
        title: 'Distribution Checks',
        description: 'Null ratios, uniqueness, and range validation',
        status: 'Awaiting API',
      },
    ],
    capabilities: [
      {
        title: 'Automated Monitors',
        description: 'Configure threshold and baseline rules across scheduled data pipelines and tables.',
      },
      {
        title: 'Incident Lifecycle',
        description: 'Track open, acknowledged, and resolved data quality alerts with severity context.',
      },
      {
        title: 'SLA Compliance',
        description: 'Measure delivery timeliness against stakeholder expectations for core datasets.',
      },
    ],
  },
  rca: {
    id: 'rca',
    title: 'Root Cause Analysis',
    eyebrow: 'Incident Diagnostics',
    summary:
      'Structured diagnostic workspace that links incidents to upstream changes, pipeline failures, and reproducible evidence chains.',
    plannedEndpoint: '/api/v1/incidents/rca',
    previewKind: 'matrix',
    matrixItems: [
      {
        title: 'Incident Trigger',
        description: 'Originating anomaly signal and affected asset',
        status: 'No Data',
      },
      {
        title: 'Correlated Changes',
        description: 'Recent schema commits, job retries, or load shifts',
        status: 'No Data',
      },
      {
        title: 'Blast Radius',
        description: 'Downstream assets impacted via lineage graph',
        status: 'No Data',
      },
      {
        title: 'Evidence Summary',
        description: 'Verified diagnostic log for human review',
        status: 'No Data',
      },
    ],
    capabilities: [
      {
        title: 'Evidence-First Findings',
        description: 'Rank likely causes using verifiable logs, timestamps, and lineage relationships.',
      },
      {
        title: 'Change Correlation',
        description: 'Align anomaly start times against upstream pipeline runs and schema updates.',
      },
      {
        title: 'Guided Triage',
        description: 'Capture analyst notes, resolution steps, and follow-up actions for accountability.',
      },
    ],
  },
  trust: {
    id: 'trust',
    title: 'Trust Center',
    eyebrow: 'Confidence & Transparency',
    summary:
      'Transparent trust assessment hub explaining why a dataset is trusted, degraded, or flagged for review without black-box scoring.',
    plannedEndpoint: '/api/v1/trust',
    previewKind: 'matrix',
    matrixItems: [
      {
        title: 'Completeness',
        description: 'Missing value and coverage checks across key columns',
        status: 'Pending Model',
      },
      {
        title: 'Freshness & Timeliness',
        description: 'Adherence to expected update cadence',
        status: 'Pending Model',
      },
      {
        title: 'Lineage Confidence',
        description: 'Verified upstream source provenance',
        status: 'Pending Model',
      },
      {
        title: 'Governance Sign-off',
        description: 'Human steward certification status',
        status: 'Pending Model',
      },
    ],
    capabilities: [
      {
        title: 'Explainable Indicators',
        description: 'Break down trust posture into clear operational dimensions rather than opaque scores.',
      },
      {
        title: 'Certification Status',
        description: 'Surface which datasets are formally verified by domain owners for executive reporting.',
      },
      {
        title: 'Risk Advisories',
        description: 'Highlight active caveats or stale upstream sources before decisions rely on the data.',
      },
    ],
  },
  governance: {
    id: 'governance',
    title: 'Governance',
    eyebrow: 'Policies & Accountability',
    summary:
      'Human-in-the-loop governance portal for data policies, ownership workflows, approval requests, and immutable audit trails.',
    plannedEndpoint: '/api/v1/governance',
    previewKind: 'table',
    tableColumns: ['Policy / Request', 'Domain', 'Steward', 'Status', 'Review Due', 'Audit Ref'],
    capabilities: [
      {
        title: 'Policy Management',
        description: 'Define retention, access classification, and quality compliance standards across domains.',
      },
      {
        title: 'Stewardship Workflows',
        description: 'Route schema changes and trust exceptions to responsible owners for explicit approval.',
      },
      {
        title: 'Accountable Audit Log',
        description: 'Maintain a traceable record of reviews, certifications, and exception rationales.',
      },
    ],
  },
}
