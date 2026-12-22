export type LineageStage = 'source' | 'transformation' | 'consumer' | 'standalone'

export interface LineageNodeData {
  id: number
  slug: string
  name: string
  schema_name: string
  asset_type: string
  domain: string
  owner: string
  source_system: string
  update_frequency: string
  is_synthetic: boolean
  stage: LineageStage
  upstream_count: number
  downstream_count: number
  upstream_slugs: string[]
  downstream_slugs: string[]
}

export interface LineageEdgeData {
  id: number
  source_id: number
  source_slug: string
  target_id: number
  target_slug: string
  relationship_type: string
  description: string
}

export interface LineageGraphResponse {
  nodes: LineageNodeData[]
  edges: LineageEdgeData[]
  total_nodes: number
  total_edges: number
  asset_types: string[]
  is_synthetic_dataset: boolean
}

export interface AssetLineageDetailResponse {
  node: LineageNodeData
  upstream_nodes: LineageNodeData[]
  downstream_nodes: LineageNodeData[]
  edges: LineageEdgeData[]
  total_upstream: number
  total_downstream: number
  is_synthetic_dataset: boolean
}
